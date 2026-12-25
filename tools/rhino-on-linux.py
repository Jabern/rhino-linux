#!/usr/bin/env python3
"""Rhino on Linux — a small setup and launch app for people who prefer not to
use the terminal. It drives the repository's own scripts (install.sh,
deploy-rhino.sh, rhino-linux), so the app and the command line always do exactly
the same thing.

Requires: Python 3, PyGObject, GTK 4, libadwaita 1.5+.
"""
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import urllib.request

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

APP_ID = "io.github.jabern.RhinoOnLinux"
REPO_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
HOME = os.path.expanduser("~")
IN_FLATPAK = bool(os.environ.get("FLATPAK_ID"))
# Wine settings from the login profile are for other programs (see tools/rhino-versions.sh)
for _name in ("WINEPREFIX", "WINEARCH", "WINESERVER", "WINELOADER", "WINEDLLPATH"):
    os.environ.pop(_name, None)
if IN_FLATPAK and not os.access(os.environ.get("WINE") or "/nonexistent", os.X_OK):
    os.environ.pop("WINE", None)   # the system's Wine isn't in the Flatpak
DATA_HOME = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share"))
CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config")), "rhino-linux")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config")
GUI_SETTINGS = os.path.join(CONFIG_DIR, "app.ini")
DOWNLOAD_URL = "https://www.rhino3d.com/download/"
RELEASES_API = "https://api.github.com/repos/Jabern/rhino-linux/releases/latest"
APP_BUNDLE = "RhinoOnLinux.flatpak"
PLUGIN_SUFFIXES = ("rhi", "yak", "gha", "ghuser", "zip", "exe", "msi")
ANSI = re.compile(r"\x1b\[[0-9;]*m")

# Script output -> (progress fraction, friendly description), in installation order.
MILESTONES = [
    (re.compile(r"\[Step 1/4\]"), 0.03, "Checking your computer"),
    (re.compile(r"\[Step 2/4\]"), 0.08, "Getting the Windows compatibility layer"),
    (re.compile(r"\[1/6\]"), 0.25, "Preparing a private Windows environment"),
    (re.compile(r"\[2/6\]"), 0.40, "Setting up fast 3D graphics"),
    (re.compile(r"\[[34]/6\]"), 0.50, "Installing fonts and settings"),
    (re.compile(r"\[[56]/6\]"), 0.58, "Adding Rhino to your applications"),
    (re.compile(r"Installing \.NET Framework 4\.8"), 0.30, "Installing .NET Framework 4.8 for Rhino 7 — this takes 15 to 40 minutes"),
    (re.compile(r"Installing core fonts"), 0.45, "Installing fonts for Rhino 7"),
    (re.compile(r"Visual C\+\+ runtime"), 0.48, "Installing the Visual C++ runtime"),
    # install.sh's step 4 comes before it launches the Rhino installer
    (re.compile(r"\[Step 4/4\]"), 0.60, "Checking the installation"),
    (re.compile(r"Launching Rhino Installer"), 0.62, "Installing Rhino — this takes a few minutes"),
    # rhino-linux --prepare
    (re.compile(r"downloading Microsoft's crossgen2"), 0.05, "Downloading Microsoft's .NET compiler"),
    (re.compile(r"precompiling Rhino \d's \.NET"), 0.10, "Precompiling Rhino's .NET code"),
    (re.compile(r"opens, draws each display mode"), 0.50, "Compiling shaders: Rhino opens and closes by itself"),
]


def read_config():
    cfg = {}
    try:
        with open(CONFIG_FILE) as f:
            for line in f:
                m = re.match(r'\s*(\w+)="?(.*?)"?\s*$', line)
                if m:
                    cfg[m.group(1)] = m.group(2)
    except OSError:
        pass
    return cfg


def wine_path():
    return read_config().get("RHINO_WINE", os.path.join(DATA_HOME, "wine-rhino/bin/wine"))


def app_version():
    """This app's version, the newest release in its metainfo; None if unknown."""
    for path in (os.path.join(REPO_DIR, "..", "metainfo", f"{APP_ID}.metainfo.xml"),  # Flatpak
                 os.path.join(REPO_DIR, "flatpak", f"{APP_ID}.metainfo.xml")):         # checkout
        try:
            with open(path) as f:
                m = re.search(r'<release version="([\d.]+)"', f.read())
        except OSError:
            continue
        if m:
            return m.group(1)
    return None


def version_tuple(version):
    return tuple(int(n) for n in re.findall(r"\d+", version or ""))


def latest_release():
    """(version, Flatpak bundle URL or None) of the latest app release on GitHub;
    pre-releases (the Wine runtime builds) are not "latest". Blocks: call it in a thread."""
    request = urllib.request.Request(RELEASES_API, headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=15) as response:
        release = json.load(response)
    bundle = next((a["browser_download_url"] for a in release.get("assets", []) if a.get("name") == APP_BUNDLE), None)
    return release.get("tag_name", "").lstrip("v"), bundle


def runtime_outdated():
    """The downloaded Wine runtime is not the one this version of the app comes with
    (install.sh's WINE_RELEASE_SHA256); a runtime built here is never outdated, nor is one
    that isn't used because the user chose another Wine."""
    runtime = os.path.join(DATA_HOME, "wine-rhino")
    if os.path.realpath(os.environ.get("WINE") or wine_path()) != os.path.realpath(os.path.join(runtime, "bin/wine")):
        return False
    try:
        with open(os.path.join(runtime, ".rhino-linux-runtime")) as f:
            stamp = f.read().strip()
        with open(os.path.join(REPO_DIR, "install.sh")) as f:
            m = re.search(r'^WINE_RELEASE_SHA256="([0-9a-f]+)"', f.read(), re.M)
    except OSError:
        return False
    return bool(m) and stamp not in (m.group(1), "local-build")


def in_thread(work, done):
    """Run work() in a thread and done(result, error) in the main loop."""
    def run():
        try:
            result, error = work(), None
        except Exception as e:  # network, disk: reported to the user
            result, error = None, e
        GLib.idle_add(lambda: done(result, error) and False)
    threading.Thread(target=run, daemon=True).start()


# Rhino major versions, newest first, and their folders under Program Files.
# Each version has its own Wine prefix; tools/rhino-versions.sh has the same rules.
RHINO_VERSIONS = ("9", "8", "7")
RHINO_DIRS = {"9": ("Rhino 9", "Rhino 9 WIP"), "8": ("Rhino 8",), "7": ("Rhino 7",)}


def legacy_prefix():
    """The single prefix of releases before 1.2 (or a custom one saved then)."""
    default = os.path.join(DATA_HOME, "prefix") if IN_FLATPAK else os.path.join(HOME, ".wine-rhino")
    return read_config().get("RHINO_PREFIX", default)


def find_rhino_dir(prefix, version):
    for name in RHINO_DIRS[version]:
        if os.path.isfile(os.path.join(prefix, "drive_c/Program Files", name, "System/Rhino.exe")):
            return name
    return None


def prefix_for(version):
    saved = read_config().get(f"RHINO_PREFIX_{version}")
    if saved:
        return saved
    if find_rhino_dir(legacy_prefix(), version):
        return legacy_prefix()
    if IN_FLATPAK:
        return os.path.join(DATA_HOME, f"prefix-rhino{version}")
    return os.path.join(HOME, f".wine-rhino{version}")


def own_prefix(prefix):
    """Whether this project made the prefix. Another one (--prefix, or a WINEPREFIX in
    the profile with releases before 1.5.55) can hold other programs."""
    ours = [os.path.join(DATA_HOME, "prefix")] + [os.path.join(DATA_HOME, f"prefix-rhino{v}") for v in RHINO_VERSIONS]
    ours += [os.path.join(HOME, ".wine-rhino")] + [os.path.join(HOME, f".wine-rhino{v}") for v in RHINO_VERSIONS]
    return os.path.realpath(prefix) in [os.path.realpath(p) for p in ours]


def rhino_folders(prefix, versions):
    """Rhino's program folders in a prefix that isn't ours: all that uninstalling removes there."""
    return [os.path.join(prefix, "drive_c/Program Files", name) for v in versions for name in RHINO_DIRS[v]
            if os.path.isdir(os.path.join(prefix, "drive_c/Program Files", name))]


def forget_prefix(version):
    """After uninstalling from a prefix that isn't ours: installed again, the version gets its own."""
    write_config(f"RHINO_PREFIX_{version}", "")
    legacy = legacy_prefix()
    if not own_prefix(legacy) and not any(find_rhino_dir(legacy, v) for v in RHINO_VERSIONS):
        write_config("RHINO_PREFIX", "")


def shaders_pending(versions):
    """Versions whose shaders weren't compiled ahead (rhino-linux --prepare leaves
    rhino-linux-warmup.done) but that have run once, so they are signed in: Rhino
    writes its settings file when it closes."""
    if read_config().get("RHINO_PREPARE_ASK") == "0":
        return []
    pending = []
    for v in versions:
        drive_c = os.path.join(prefix_for(v), "drive_c")
        if os.path.exists(os.path.join(drive_c, "users/Public/rhino-linux-warmup.done")):
            continue
        if glob.glob(os.path.join(drive_c, f"users/*/AppData/Roaming/McNeel/Rhinoceros/{v}.0/settings/"
                                           "settings-Scheme__Default.xml")):
            pending.append(v)
    return pending


def installed_versions():
    """Installed major versions, newest first."""
    return [v for v in RHINO_VERSIONS if find_rhino_dir(prefix_for(v), v)]


def rhino_name(version):
    """Rhino's folder under Program Files for this version, e.g. "Rhino 9 WIP"."""
    return find_rhino_dir(prefix_for(version), version)


def rhino_installed():
    return bool(installed_versions())


def version_from_installer(path):
    """rhino_en-us_8.36….exe -> "8"; None when the name does not say."""
    m = re.match(r"rhino[_-]([a-z]{2}-[a-z]{2}[_-])?(\d+)\.", os.path.basename(path or "").lower())
    return m.group(2) if m and m.group(2) in RHINO_VERSIONS else None


def launcher():
    if IN_FLATPAK:
        return shutil.which("rhino-linux") or "rhino-linux"
    local = os.path.join(HOME, ".local/bin/rhino-linux")
    return local if os.path.exists(local) else (shutil.which("rhino-linux") or local)


def run_quiet(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def write_config(key, value):
    """Set KEY="VALUE" in the launcher's config, keeping every other line, as
    rhino_config_set does; an empty value removes the key."""
    try:
        with open(CONFIG_FILE) as f:
            lines = [line for line in f if not line.startswith(key + "=")]
    except OSError:
        lines = ["# Rhino on Linux configuration\n"]
    if value:
        lines.append(f'{key}="{value.replace(chr(34), "")}"\n')
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE + ".tmp", "w") as f:
        f.writelines(lines)
    os.replace(CONFIG_FILE + ".tmp", CONFIG_FILE)


def graphics_cards():
    """Vulkan devices as (kind, name), kind "gpu" or "cpu" (software); [] without
    Vulkan. tools/list-gpus.py runs apart, so a faulty driver cannot take the app down."""
    out = run_quiet(sys.executable, "-I", os.path.join(REPO_DIR, "tools", "list-gpus.py"))
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if "\t" in line]


def amd_render_gpu(versions):
    """(gfx target, runtime installed) for an AMD GPU the Cycles of an installed Rhino has
    kernels for (tools/rhino-hip.sh status), or None."""
    for v in versions:
        out = run_quiet("bash", os.path.join(REPO_DIR, "tools", "rhino-hip.sh"), "status", prefix_for(v)).split()
        if len(out) == 2:
            return out[0], out[1] == "installed"
    return None


def menu_files(version):
    """The menu entry and icon rhino_write_menu_entries writes for a version, in
    the host's ~/.local/share (HOME is the real home folder in the Flatpak)."""
    share = os.path.join(HOME, ".local/share")
    if IN_FLATPAK:
        app = os.environ['FLATPAK_ID']
        entry, icon = f"{app}.Rhino{version}.desktop", f"{app}.Rhino{version}.png"
        # the icon is in the app's own data folder (before 1.3.1, in ~/.local/share)
        data = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".var/app", app, "data"))
        return [os.path.join(share, "applications", entry), os.path.join(data, "icons", icon),
                os.path.join(share, "icons/hicolor/256x256/apps", icon)]
    entry, icon = f"rhino-{version}-version.desktop", f"rhino-on-linux-rhino{version}.png"
    return [os.path.join(share, "applications", entry), os.path.join(share, "icons/hicolor/256x256/apps", icon)]


def spawn(cmd, **kwargs):
    """Start a program the app does not wait for; GLib collects its exit
    status, so a closed Rhino does not linger as a zombie process."""
    proc = subprocess.Popen(cmd, **kwargs)
    GLib.child_watch_add(GLib.PRIORITY_DEFAULT, proc.pid, lambda *_: None)
    return proc


def refresh_menu_entries():
    """One menu entry per installed version, in the background; also brings the
    entries of an earlier release up to date."""
    try:
        spawn(["bash", "-c", '. "$1" && rhino_write_menu_entries', "bash",
               os.path.join(REPO_DIR, "tools", "rhino-versions.sh")],
              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


# --- system checks -------------------------------------------------------------

def check_graphics():
    cards = graphics_cards()
    gpus = [name for kind, name in cards if kind == "gpu"]
    if gpus:
        return True, "3D graphics ready", ", ".join(gpus)
    if cards:
        return False, "No 3D graphics driver", "Only software rendering was found. Install the driver for your graphics card."
    if run_quiet("sh", "-c", "ldconfig -p | grep -q libvulkan.so.1 && echo yes").strip():
        return True, "3D graphics available", "Vulkan is installed"
    return False, "3D graphics are not set up", "Install the Vulkan driver for your graphics card (your distribution's driver manager can do this)."


def check_disk():
    free_gb = shutil.disk_usage(HOME).free / 1e9
    if free_gb >= 15:
        return True, "Enough free space", f"{free_gb:.0f} GB free"
    return False, "Low disk space", f"{free_gb:.0f} GB free — Rhino needs about 15 GB"


def check_tools():
    missing = [t for t in ("curl", "tar") if not shutil.which(t)]
    if not any(shutil.which(t) for t in ("cabextract", "bsdtar", "7z")):
        missing.append("cabextract")
    if not missing:
        return True, "Everything needed is installed", "curl, tar and an archive tool are present"
    return False, "A few small tools are missing", "Please install: " + ", ".join(missing)


NTSYNC_COMMAND = "echo ntsync | sudo tee /etc/modules-load.d/ntsync.conf && sudo modprobe ntsync"


def ntsync_state():
    """'on', 'off' (the kernel has ntsync, usually as a module that is not
    loaded) or 'old' (the kernel predates ntsync, added in Linux 6.14)."""
    if os.access("/dev/ntsync", os.R_OK | os.W_OK):
        return "on"
    m = re.match(r"(\d+)\.(\d+)", os.uname().release)
    return "off" if m and (int(m.group(1)), int(m.group(2))) >= (6, 14) else "old"


def check_sync():
    state = ntsync_state()
    if state == "on":
        return True, "Fast multithreading available", "Your kernel supports ntsync"
    if state == "off":
        return True, "Fast multithreading is switched off", "Optional: one command turns on ntsync, which makes Rhino a little faster"
    return True, "Standard multithreading", "Optional: Linux 6.14 or newer comes with ntsync, which makes Rhino a little faster"


CHECKS = [check_graphics, check_disk, check_tools, check_sync]

# 3Dconnexion 3D mice, as in tools/70-rhino-3d-mouse.rules
THREE_D_MICE = {0x046D: {0xC603, 0xC605, 0xC606, 0xC621, 0xC623, 0xC625, 0xC626, 0xC627, 0xC628, 0xC629,
                         0xC62B, 0xC640},
                0x256F: {0xC62E, 0xC62F, 0xC631, 0xC632, 0xC633, 0xC635, 0xC636, 0xC63A, 0xC652}}
THREE_D_MOUSE_RULES = "70-rhino-3d-mouse.rules"


def blocked_3d_mice():
    """Names of the 3D mice plugged in that Rhino can't read: Wine opens them through
    /dev/hidraw*, which only root may open until a udev rule gives it to the user."""
    names = []
    try:
        entries = sorted(os.listdir("/sys/class/hidraw"))
    except OSError:
        return names
    for entry in entries:
        try:
            with open(os.path.join("/sys/class/hidraw", entry, "device/uevent")) as f:
                info = dict(line.rstrip("\n").split("=", 1) for line in f if "=" in line)
            _bus, vid, pid = (int(x, 16) for x in info["HID_ID"].split(":"))
        except (OSError, KeyError, ValueError):
            continue
        if pid in THREE_D_MICE.get(vid, ()) and not os.access(os.path.join("/dev", entry), os.R_OK | os.W_OK):
            names.append(info.get("HID_NAME", "").strip() or "3D mouse")
    return names


def three_d_mouse_command():
    """The command that installs the udev rule, from a copy in the data folder: the same
    path outside the Flatpak, where the command runs."""
    src = os.path.join(REPO_DIR, "tools", THREE_D_MOUSE_RULES)
    dest = os.path.join(DATA_HOME, "rhino-linux", THREE_D_MOUSE_RULES)
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copyfile(src, dest)
    except OSError:
        return None
    return (f"sudo install -m 644 {shlex.quote(dest)} /etc/udev/rules.d/ && "
            "sudo udevadm control --reload && sudo udevadm trigger")


def app_icon_path():
    """Rhino's icon: the copy deploy-rhino.sh installs, else the one shipped with this app
    (a fresh install has not run the deploy step yet)."""
    data = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share"))
    for path in (os.path.join(data, "rhino-linux/rhino9-256.png"), os.path.join(REPO_DIR, "tools/rhino9-256.png")):
        if os.path.isfile(path):
            return path
    return None


def version_icon_path(version):
    """The version's own icon, read from its Rhino.exe for its menu entry; else the app's."""
    icon = menu_files(version)[1]
    return icon if os.path.isfile(icon) else app_icon_path()


def app_status_page(title, description):
    """Status page showing Rhino's icon when the deploy step has installed it."""
    page = Adw.StatusPage(title=title, description=description)
    icon = app_icon_path()
    try:
        page.set_paintable(Gdk.Texture.new_from_filename(icon))
    except (GLib.Error, TypeError):
        page.set_icon_name("applications-graphics-symbolic")
    return page


def app_header(title, description, icon=None):
    """Compact icon and title for pages with more content below."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=12)
    icon = icon or app_icon_path()
    if icon:
        box.append(Gtk.Image(file=icon, pixel_size=96, margin_bottom=6))
    else:
        box.append(Gtk.Image(icon_name="applications-graphics-symbolic", pixel_size=96, margin_bottom=6))
    label = Gtk.Label(label=title)
    label.add_css_class("title-1")
    box.append(label)
    box.append(Gtk.Label(label=description, wrap=True, justify=Gtk.Justification.CENTER))
    return box


def find_installer():
    downloads = os.path.join(HOME, "Downloads")
    try:
        found = [os.path.join(downloads, f) for f in os.listdir(downloads)
                 if f.lower().startswith("rhino") and f.lower().endswith(".exe")]
    except OSError:
        return None
    return max(found, key=os.path.getmtime) if found else None


# --- user interface -----------------------------------------------------------

class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Rhino on Linux", default_width=640, default_height=720)
        self.expert = self.load_expert()
        self.installer = find_installer()
        self.install_version = version_from_installer(self.installer) or "8"
        self.tool_version = None
        self.log_lines = []
        self.proc = None
        self.cancelled = False
        self.exit_status = 0

        self.toasts = Adw.ToastOverlay()
        self.nav = Adw.NavigationView()
        self.toasts.set_child(self.nav)
        self.set_content(self.toasts)

        drop = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY)
        drop.connect("drop", lambda _t, f, _x, _y: self.install_plugin(f.get_path()) or True)
        self.toasts.add_controller(drop)

        action = Gio.SimpleAction.new_stateful("expert", None, GLib.Variant.new_boolean(self.expert))
        action.connect("change-state", self.on_expert)
        self.add_action(action)
        for name, cb in (("about", self.on_about), ("report", self.on_report)):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", cb)
            self.add_action(a)
        for name, cb in (("repair-version", lambda _a, v: self.repair([v.get_string()])),
                         ("uninstall-version", lambda _a, v: self.on_uninstall(version=v.get_string()))):
            a = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            a.connect("activate", cb)
            self.add_action(a)

        self.show_start()

    # settings
    def load_expert(self):
        try:
            with open(GUI_SETTINGS) as f:
                return "expert=1" in f.read()
        except OSError:
            return False

    def save_expert(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(GUI_SETTINGS, "w") as f:
            f.write(f"expert={int(self.expert)}\n")

    # common page scaffolding
    def page(self, title, child, tag):
        header = Adw.HeaderBar()
        menu = Gio.Menu()
        menu.append("Expert mode", "win.expert")
        menu.append("Create a problem report", "win.report")
        menu.append("About", "win.about")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu"))
        view = Adw.ToolbarView()
        view.add_top_bar(header)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True)
        clamp = Adw.Clamp(maximum_size=560, child=child, margin_top=12, margin_bottom=24, margin_start=12, margin_end=12)
        scroll.set_child(clamp)
        view.set_content(scroll)
        return Adw.NavigationPage(title=title, child=view, tag=tag)

    @staticmethod
    def pill(label, primary=True):
        b = Gtk.Button(label=label, halign=Gtk.Align.CENTER)
        b.add_css_class("pill")
        if primary:
            b.add_css_class("suggested-action")
        return b

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=4))

    def show_start(self):
        self.nav.replace([self.home_page() if rhino_installed() else self.welcome_page()])

    # welcome -> checks -> installer -> install -> done
    def welcome_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        status = app_status_page("Welcome", "Let's get Rhino running on Linux.\n"
                                            "This takes a few minutes and needs no terminal.")
        box.append(status)
        start = self.pill("Get Started")
        start.connect("clicked", lambda *_: self.nav.push(self.checks_page()))
        box.append(start)
        return self.page("Rhino on Linux", box, "welcome")

    def checks_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        group = Adw.PreferencesGroup(title="Your computer",
                                     description="Checking that everything Rhino needs is in place.")
        ok_all = True
        for check in CHECKS:
            ok, title, detail = check()
            ok_all &= ok
            row = Adw.ActionRow(title=title, subtitle=detail)
            icon = Gtk.Image(icon_name="object-select-symbolic" if ok else "dialog-warning-symbolic")
            icon.add_css_class("success" if ok else "warning")
            row.add_prefix(icon)
            group.add(row)
        box.append(group)
        if not ok_all:
            box.append(Gtk.Label(label="You can continue, but fix the warnings above if Rhino does not start.",
                                 wrap=True, css_classes=["dim-label"]))
        nxt = self.pill("Continue")
        nxt.connect("clicked", lambda *_: self.nav.push(self.installer_page()))
        box.append(nxt)
        return self.page("Check", box, "checks")

    def installer_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        group = Adw.PreferencesGroup(title="The Rhino installer",
                                     description="Download Rhino 7, 8 or 9 from McNeel with your account, then choose the file here. "
                                                 "Each version gets its own Windows environment, so several can be installed side by side.")
        get = Adw.ActionRow(title="Download Rhino", subtitle="Opens the official download page", activatable=True)
        get.add_suffix(Gtk.Image(icon_name="web-browser-symbolic"))
        get.connect("activated", lambda *_: Gtk.UriLauncher(uri=DOWNLOAD_URL).launch(self, None, None, None))
        group.add(get)
        self.file_row = Adw.ActionRow(title="Installer file", activatable=True)
        self.file_row.add_suffix(Gtk.Image(icon_name="document-open-symbolic"))
        self.file_row.connect("activated", self.on_choose_file)
        group.add(self.file_row)
        # Shown when the file name does not tell which version it installs.
        self.version_row = Adw.ComboRow(title="Rhino version", subtitle="The file name does not say which version this is",
                                        model=Gtk.StringList.new([f"Rhino {v}" for v in RHINO_VERSIONS]))
        self.version_row.connect("notify::selected", self.on_version_selected)
        group.add(self.version_row)
        box.append(group)
        self.version_note = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, css_classes=["dim-label"])
        box.append(self.version_note)
        self.install_btn = self.pill("Install Rhino")
        self.install_btn.connect("clicked", lambda *_: self.start_install())
        box.append(self.install_btn)
        self.update_file_row()
        return self.page("Installer", box, "installer")

    def on_version_selected(self, row, _pspec):
        self.install_version = RHINO_VERSIONS[row.get_selected()]
        self.update_version_note()

    def update_version_note(self):
        v = self.install_version
        notes = []
        if v in installed_versions():
            notes.append(f"{rhino_name(v)} is already installed: this updates it, keeping your settings and sign-in.")
        if v == "7":
            notes.append("Rhino 7 needs Microsoft's .NET Framework 4.8, which this app installs first. "
                         "That makes the first installation take 30 to 60 minutes.")
        self.version_note.set_label("\n\n".join(notes))
        self.version_note.set_visible(bool(notes))
        self.install_btn.set_label(f"Install Rhino {v}" if self.installer else "Install Rhino")

    def update_file_row(self):
        detected = version_from_installer(self.installer)
        if self.installer:
            what = f" — Rhino {detected}" if detected else ""
            self.file_row.set_subtitle(os.path.basename(self.installer) + what)
        else:
            self.file_row.set_subtitle("Choose the downloaded rhino_….exe")
        if detected:
            self.install_version = detected
        self.version_row.set_visible(bool(self.installer) and not detected)
        self.version_row.set_selected(RHINO_VERSIONS.index(self.install_version))
        self.install_btn.set_sensitive(bool(self.installer))
        self.update_version_note()

    def on_choose_file(self, *_):
        dialog = Gtk.FileDialog(title="Choose the Rhino installer")
        flt = Gtk.FileFilter(name="Windows installers")
        flt.add_suffix("exe")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(flt)
        dialog.set_filters(filters)
        if os.path.isdir(os.path.join(HOME, "Downloads")):
            dialog.set_initial_folder(Gio.File.new_for_path(os.path.join(HOME, "Downloads")))

        def done(dlg, res):
            try:
                f = dlg.open_finish(res)
            except GLib.Error:
                return
            self.installer = f.get_path()
            self.update_file_row()
        dialog.open(self, None, done)

    # running the scripts
    def progress_page(self, title):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=24)
        if hasattr(Adw, "Spinner"):  # libadwaita 1.6+
            self.spinner = Adw.Spinner(height_request=48)
        else:
            self.spinner = Gtk.Spinner(spinning=True, height_request=48)
        box.append(self.spinner)
        self.step_label = Gtk.Label(label="Starting…", wrap=True, justify=Gtk.Justification.CENTER)
        self.step_label.add_css_class("title-3")
        box.append(self.step_label)
        self.bar = Gtk.ProgressBar(margin_start=24, margin_end=24)
        box.append(self.bar)
        self.log_view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                                     top_margin=8, bottom_margin=8, left_margin=8, right_margin=8)
        log_scroll = Gtk.ScrolledWindow(min_content_height=260, child=self.log_view)
        log_scroll.add_css_class("card")
        expander = Gtk.Expander(label="Details", child=log_scroll, expanded=self.expert)
        box.append(expander)
        self.cancel_btn = Gtk.Button(label="Cancel", halign=Gtk.Align.CENTER)
        self.cancel_btn.add_css_class("pill")
        self.cancel_btn.connect("clicked", self.on_cancel)
        box.append(self.cancel_btn)
        page = self.page(title, box, "progress")
        page.set_can_pop(False)
        return page

    def on_cancel(self, *_):
        """Stop the running step: it runs in a session of its own (setsid), so its
        whole process group goes, Wine processes it started included."""
        if self.proc is None:
            return
        self.cancelled = True
        self.cancel_btn.set_sensitive(False)
        self.step_label.set_label("Stopping…")
        pid = self.proc.get_identifier()
        if not pid:
            return
        sid = int(pid)

        def kill(sig):
            # the whole session: timeout(1) puts what it runs (winetricks, an
            # installer) in a process group of its own, which killpg would miss
            for entry in os.listdir("/proc"):
                if not entry.isdigit():
                    continue
                try:
                    with open(f"/proc/{entry}/stat") as f:
                        fields = f.read().rsplit(")", 1)[1].split()
                    if int(fields[3]) == sid:
                        os.kill(int(entry), sig)
                except (OSError, IndexError, ValueError):
                    pass
            return False
        kill(signal.SIGTERM)
        GLib.timeout_add_seconds(5, kill, signal.SIGKILL)

    def run_script(self, title, argv, on_done):
        if self.proc is not None:  # a double click, or a second step while one runs
            self.toast("Wait until this step finishes, or click Cancel")
            return
        self.log_lines = []
        self.cancelled = False
        # its own session and process group, so Cancel can stop all of it
        if shutil.which("setsid"):
            argv = ["setsid"] + list(argv)
        self.nav.push(self.progress_page(title))
        env = dict(os.environ)
        env.pop("WINEDLLOVERRIDES", None)
        launcher_ = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
        for k, v in env.items():
            launcher_.setenv(k, v, True)
        launcher_.set_cwd(REPO_DIR)
        try:
            self.proc = launcher_.spawnv(argv)
        except GLib.Error as e:
            self.finish(False, str(e), on_done)
            return
        stream = Gio.DataInputStream.new(self.proc.get_stdout_pipe())
        # The script's end is its exit, not the end of its output: Wine's background
        # processes (wineserver, services, whatever the Rhino installer leaves running)
        # inherit the pipe and can keep it open until the session ends, and the setup
        # then never finished in the app although it was done.
        self.reading = Gio.Cancellable()
        self.proc.wait_check_async(None, lambda p, r: self.on_exit(p, r, on_done))
        self.read_line(stream)

    def read_line(self, stream):
        cancellable = self.reading

        def got(src, res):
            # A line that is not UTF-8 (a Windows installer's output) raises; it is
            # consumed, so go on reading: stopping filled the pipe and hung the setup.
            try:
                line, _ = src.read_line_finish_utf8(res)
            except GLib.Error as e:
                if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED):
                    return
                line = "\ufffd"
            if line is None:
                return
            self.on_output(ANSI.sub("", line))
            self.read_line(stream)
        stream.read_line_async(GLib.PRIORITY_DEFAULT, cancellable, got)

    def on_output(self, line):
        self.log_lines.append(line)
        buf = self.log_view.get_buffer()
        buf.insert(buf.get_end_iter(), line + "\n")
        self.log_view.scroll_to_mark(buf.get_insert(), 0, False, 0, 0)
        for pattern, fraction, text in MILESTONES:
            if pattern.search(line) and fraction >= self.bar.get_fraction():
                self.bar.set_fraction(fraction)
                self.step_label.set_label(text)

    def on_exit(self, proc, res, on_done):
        try:
            ok = proc.wait_check_finish(res)
        except GLib.Error:
            ok = False
        self.exit_status = proc.get_exit_status() if proc.get_if_exited() else -1

        # the script's last lines may still be in the pipe: give them a moment, then stop
        # reading (the pipe may never close, see run_script)
        def done():
            self.reading.cancel()
            tail = "\n".join(l for l in self.log_lines[-8:] if l.strip())
            self.finish(ok, tail, on_done)
            return False
        GLib.timeout_add(500, done)

    def finish(self, ok, detail, on_done):
        self.proc = None
        self.spinner.set_visible(False)
        self.bar.set_fraction(1.0 if ok else self.bar.get_fraction())
        if self.cancelled:
            self.cancelled = False
            self.nav.replace([self.home_page()] if rhino_installed() else [self.welcome_page()])
            self.toast("Stopped. Nothing you had is lost; you can start it again.")
            return
        on_done(ok, detail)

    def start_install(self):
        argv = [os.path.join(REPO_DIR, "install.sh"), "-y", "--installer", self.installer,
                "--version", self.install_version]
        self.run_script(f"Installing Rhino {self.install_version}", argv, self.install_done)

    def install_done(self, ok, detail):
        v = self.install_version
        if ok and v in installed_versions():
            if v == "7":  # its installer precompiles .NET itself
                self.show_ready(v)
                return
            # .NET code is precompiled now: no Rhino window, no sign-in. The shaders need
            # Rhino running, which needs it licensed: the home page offers them after the
            # first sign-in (shaders_pending).
            self.run_script(f"Precompiling {rhino_name(v)}'s .NET code",
                            [launcher(), "--version", v, "--prepare=dotnet"],
                            lambda _ok, _detail: self.show_ready(v))
        else:
            self.show_failure("The installation did not finish", detail)

    def ask_prepare(self, versions, then):
        """Offer rhino-linux --prepare: shaders (and .NET for Rhino 8 and 9) compiled
        now, so the first draw in each display mode doesn't stall Rhino."""
        all_names = [rhino_name(v) for v in versions]
        names = all_names[0] if len(all_names) == 1 else ", ".join(all_names[:-1]) + " and " + all_names[-1]
        does = ("opens once by itself, draws each display mode and closes" if len(versions) == 1 else
                "each open once by themselves, draw each display mode and close")
        body = f"{names} {does}, so your graphics driver compiles its shaders now instead of while you work. "
        if any(v != "7" for v in versions):
            body += ("Rhino's .NET code is precompiled too (Microsoft's compiler is downloaded once, "
                     "about 12 MB). ")
        body += "This takes a few minutes. If Rhino asks you to sign in, sign in."
        dialog = Adw.AlertDialog(heading="Prepare Rhino for a smooth start?", body=body)
        dialog.add_response("skip", "Not now")
        dialog.add_response("prepare", "Prepare")
        dialog.set_response_appearance("prepare", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("prepare")
        dialog.set_close_response("skip")

        def answered(_dlg, response):
            if response != "prepare":
                then()
                return
            script = ('st=0; for v in "$@"; do "$0" --version "$v" --prepare || st=1; done; exit $st')
            self.run_script(f"Preparing {names}", ["sh", "-c", script, launcher(), *versions],
                            lambda ok, detail: self.prepare_done(ok, then))
        dialog.connect("response", answered)
        dialog.present(self)

    def prepare_done(self, ok, then):
        then()
        self.toast("Rhino is prepared" if ok else "Preparing didn't finish; Rhino works as before")

    def on_prepare(self, *_):
        self.ask_prepare(installed_versions(), lambda: self.nav.replace([self.home_page()]))

    def show_ready(self, v):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        box.append(Adw.StatusPage(icon_name="object-select-symbolic", title=f"{rhino_name(v)} is ready",
                                  description="You'll also find Rhino in your applications menu. "
                                              "The first start asks you to sign in with your Rhino account. "
                                              "After that, this app offers to compile Rhino's shaders, so it "
                                              "doesn't pause the first time you use a display mode."))
        open_btn = self.pill(f"Open {rhino_name(v)}")
        open_btn.connect("clicked", lambda *_: self.on_open_rhino(v))
        box.append(open_btn)
        self.nav.replace([self.home_page(), self.page("Done", box, "done")])

    def show_failure(self, title, detail):
        dialog = Adw.AlertDialog(heading=title,
                                 body="Nothing was lost. You can try again, or create a problem report "
                                      "(menu → Create a problem report) and share it with us.")
        if detail:
            label = Gtk.Label(label=detail, wrap=True, xalign=0, selectable=True)
            label.add_css_class("monospace")
            label.add_css_class("caption")
            dialog.set_extra_child(Gtk.Expander(label="Technical details", child=label, expanded=self.expert))
        dialog.add_response("ok", "OK")
        if self.nav.get_visible_page().get_tag() == "progress":
            self.nav.pop()
        dialog.present(self)

    # home screen for an existing installation
    def home_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        versions = installed_versions()
        if len(versions) == 1:
            v = versions[0]
            box.append(app_header(rhino_name(v), "Installed and ready.", version_icon_path(v)))
            open_btn = self.pill("Open Rhino")
            open_btn.connect("clicked", lambda *_: self.on_open_rhino(v))
            box.append(open_btn)
        else:
            box.append(app_header("Rhino on Linux", f"{len(versions)} versions of Rhino are installed."))
        if runtime_outdated():
            box.append(self.runtime_update_group())
        pending = shaders_pending(versions)
        if pending:
            box.append(self.shaders_group(pending))
        box.append(self.versions_group(versions))

        gpus = [name for kind, name in graphics_cards() if kind == "gpu"]
        if len(gpus) > 1:
            box.append(self.graphics_group(gpus))
        box.append(self.opengl_group())
        box.append(self.webview_group())
        box.append(self.wpf_group())
        amd_gpu = amd_render_gpu(versions)
        if amd_gpu:
            box.append(self.amd_render_group(*amd_gpu))
        box.append(self.scale_group())

        plugins = Adw.PreferencesGroup(title="Plug-ins",
                                       description="You can also drop a plug-in file on this window, or double-click it in your file manager.")
        row = Adw.ActionRow(title="Install a plug-in…", subtitle="Bella, V-Ray, Grasshopper add-ons: .rhi, .yak, .gha, .zip or an installer",
                            activatable=True)
        row.add_prefix(Gtk.Image(icon_name="list-add-symbolic"))
        row.connect("activated", self.on_choose_plugin)
        plugins.add(row)
        box.append(plugins)

        if ntsync_state() == "off":
            box.append(self.ntsync_group())
        mice = blocked_3d_mice()
        command = three_d_mouse_command() if mice else None
        if command:
            box.append(self.three_d_mouse_group(mice[0], command))

        group = Adw.PreferencesGroup(title="Maintenance")
        for title, subtitle, icon, cb in (
            ("Check for updates", "Get the newest fixes for Rhino on Linux", "software-update-available-symbolic", self.on_update),
            ("Prepare for a smooth start", "Compile shaders and .NET code now instead of while you work, "
             "for example after a graphics driver update", "media-playback-start-symbolic", self.on_prepare),
            ("Repair", "Restore the settings Rhino needs, keeping your files and sign-in", "applications-engineering-symbolic", self.on_repair),
            ("Rhino is stuck", "Close every part of Rhino that is still running", "process-stop-symbolic", self.on_stop),
            ("Uninstall", "Remove Rhino and everything this app installed", "user-trash-symbolic", self.on_uninstall),
        ):
            row = Adw.ActionRow(title=title, subtitle=subtitle, activatable=True)
            row.add_prefix(Gtk.Image(icon_name=icon))
            row.connect("activated", cb)
            group.add(row)
        box.append(group)

        if self.expert:
            box.append(self.expert_group())
        return self.page("Rhino on Linux", box, "home")

    def shaders_group(self, versions):
        """Rhino has been used (so it is signed in) but its shaders weren't compiled ahead."""
        group = Adw.PreferencesGroup()
        names = " and ".join(rhino_name(v) for v in versions)
        row = Adw.ActionRow(title="Prepare for a smooth start",
                            subtitle=f"{names} can compile its shaders now, so it doesn't pause the first "
                                     "time you use a display mode")
        row.add_prefix(Gtk.Image(icon_name="media-playback-start-symbolic"))
        button = Gtk.Button(label="Prepare", valign=Gtk.Align.CENTER)
        button.add_css_class("suggested-action")
        button.connect("clicked", lambda *_: self.ask_prepare(versions, lambda: self.nav.replace([self.home_page()])))
        row.add_suffix(button)
        hide = Gtk.Button(icon_name="window-close-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Don't ask again")
        hide.add_css_class("flat")

        def dismiss(*_):
            write_config("RHINO_PREPARE_ASK", "0")
            self.nav.replace([self.home_page()])
            self.toast("You'll find it under Maintenance")
        hide.connect("clicked", dismiss)
        row.add_suffix(hide)
        group.add(row)
        return group

    def runtime_update_group(self):
        """After the app was updated: the Wine runtime it comes with isn't installed yet."""
        group = Adw.PreferencesGroup()
        row = Adw.ActionRow(title="Finish updating", subtitle="This version of Rhino on Linux comes with a newer "
                                                              "Windows compatibility layer")
        row.add_prefix(Gtk.Image(icon_name="software-update-available-symbolic"))
        button = Gtk.Button(label="Update", valign=Gtk.Align.CENTER)
        button.add_css_class("suggested-action")
        button.connect("clicked", lambda *_: self.update_runtime())
        row.add_suffix(button)
        group.add(row)
        return group

    def graphics_group(self, gpus):
        """With several graphics cards: the one Rhino draws with (RHINO_GPU, which
        rhino-linux passes to DXVK as DXVK_FILTER_DEVICE_NAME)."""
        group = Adw.PreferencesGroup(title="Graphics card",
                                     description="With several graphics cards, Rhino can hang at its start screen. "
                                                 "Choose the card your monitor is connected to.")
        choices = ["Automatic"] + gpus
        row = Adw.ComboRow(title="Rhino uses", model=Gtk.StringList.new(choices))
        current = read_config().get("RHINO_GPU", "")
        row.set_selected(choices.index(current) if current in gpus else 0)

        def changed(combo, _param):
            name = choices[combo.get_selected()]
            write_config("RHINO_GPU", "" if name == "Automatic" else name)
            self.toast("Rhino chooses its graphics card itself from its next start" if name == "Automatic"
                       else f"Rhino uses the {name} from its next start")
        row.connect("notify::selected", changed)
        group.add(row)
        return group

    def opengl_group(self):
        """OpenGL for the viewports of Rhino 7 and 8 (RHINO_GL, which rhino-linux reads):
        the native driver, or Mesa's Zink on Vulkan."""
        group = Adw.PreferencesGroup(title="OpenGL",
                                     description="Rhino 7 and 8 draw their viewports with OpenGL, and Rhino 9 when set to it.")
        choices = [("", "Native driver", "The graphics driver's own OpenGL"),
                   ("zink", "Zink", "Mesa's OpenGL on Vulkan; Rhino 7's viewport may lag one redraw")]
        row = Adw.ComboRow(title="Viewports use", model=Gtk.StringList.new([c[1] for c in choices]))
        index = 1 if read_config().get("RHINO_GL") == "zink" else 0
        row.set_selected(index)
        row.set_subtitle(choices[index][2])

        def changed(combo, _param):
            key, name, subtitle = choices[combo.get_selected()]
            combo.set_subtitle(subtitle)
            write_config("RHINO_GL", key)
            self.toast(f"Rhino uses {'Zink' if key else 'the native driver'} from its next start")
        row.connect("notify::selected", changed)
        group.add(row)
        return group

    def webview_group(self):
        """The browser behind Rhino 8 and 9's web panels (RHINO_WEBVIEW, which rhino-linux
        reads): WebView2-Linux, or Microsoft's Edge WebView2 in the prefix."""
        group = Adw.PreferencesGroup(title="Web panels",
                                     description="Rhino 8 and 9 show the Script Editor, some panels and the "
                                                 "Rhino account sign-in in an embedded browser.")
        choices = [("", "WebView2-Linux", "A Linux Chromium that Wine embeds in Rhino's windows"),
                   ("edge", "Microsoft Edge WebView2", "Microsoft's WebView2 runtime, running in Wine")]
        row = Adw.ComboRow(title="Browser", model=Gtk.StringList.new([c[1] for c in choices]))
        index = 1 if read_config().get("RHINO_WEBVIEW") == "edge" else 0
        row.set_selected(index)
        row.set_subtitle(choices[index][2])

        def changed(combo, _param):
            key, name, subtitle = choices[combo.get_selected()]
            combo.set_subtitle(subtitle)
            write_config("RHINO_WEBVIEW", key)
            self.toast(f"Rhino uses {name} from its next start")
        row.connect("notify::selected", changed)
        group.add(row)
        return group

    def wpf_group(self):
        """How Rhino's WPF panels and dialogs draw (RHINO_WPF, which rhino-linux reads):
        on the GPU, or in software when the GPU draws them wrong."""
        group = Adw.PreferencesGroup(title="Panels and dialogs",
                                     description="Rhino 8 and 9's WPF panels and dialogs draw with Direct3D on the GPU. "
                                                 "Switch to software if they flicker, stay black or crash Rhino. "
                                                 "Rhino 7 always draws them in software.")
        choices = [("", "GPU", "Direct3D on your graphics card"),
                   ("software", "Software", "Drawn by the CPU: slower; plug-ins' WPF 3D views still use the GPU")]
        row = Adw.ComboRow(title="Drawing", model=Gtk.StringList.new([c[1] for c in choices]))
        index = 1 if read_config().get("RHINO_WPF") == "software" else 0
        row.set_selected(index)
        row.set_subtitle(choices[index][2])

        def changed(combo, _param):
            key, name, subtitle = choices[combo.get_selected()]
            combo.set_subtitle(subtitle)
            write_config("RHINO_WPF", key)
            self.toast(f"Panels and dialogs draw with {'software' if key else 'the GPU'} from Rhino's next start")
        row.connect("notify::selected", changed)
        group.add(row)
        return group

    def amd_render_group(self, target, installed):
        """Rhino Render and Raytraced on an AMD GPU Cycles supports: the HIP runtime
        tools/rhino-hip.sh downloads; on unless RHINO_HIP=0."""
        group = Adw.PreferencesGroup(title="AMD GPU rendering",
                                     description="Rhino Render and the Raytraced display mode render on the GPU "
                                                 "with AMD's HIP runtime, which this app downloads (about 45 MB).")
        row = Adw.SwitchRow(title="Render with the AMD GPU")
        row.set_active(read_config().get("RHINO_HIP") != "0")

        def subtitle(state):
            row.set_subtitle({"installed": f"Ready ({target})", "missing": f"{target}: downloads at Rhino's next start",
                              "downloading": "Downloading…", "off": "Rhino renders on the CPU"}[state])
        subtitle(("installed" if installed else "missing") if row.get_active() else "off")

        def downloaded(_result, error):
            if error:
                subtitle("missing")
                self.toast("Could not download the HIP runtime; Rhino tries again at its next start")
            else:
                subtitle("installed")
                self.toast("Rhino renders on the AMD GPU from its next start")

        def changed(switch, _param):
            if switch.get_active():
                write_config("RHINO_HIP", "")
                subtitle("downloading")
                in_thread(lambda: subprocess.run(["bash", os.path.join(REPO_DIR, "tools", "rhino-hip.sh"), "install"],
                                                 check=True, capture_output=True, timeout=1800), downloaded)
            else:
                write_config("RHINO_HIP", "0")
                subtitle("off")
                self.toast("Rhino renders on the CPU from its next start")
        row.connect("notify::active", changed)
        group.add(row)
        return group

    def scale_group(self):
        """UI scale (RHINO_SCALE, a percentage that rhino-linux sets as Wine's dpi), as
        Windows' display scaling: Rhino's menus, toolbars and panels follow it."""
        group = Adw.PreferencesGroup(title="Display",
                                     description="Make Rhino's menus, toolbars and panels larger, "
                                                 "as with Windows' display scaling.")
        choices = ["100", "125", "150", "175", "200", "250", "300"]
        row = Adw.ComboRow(title="Interface size", model=Gtk.StringList.new([c + " %" for c in choices]))
        current = read_config().get("RHINO_SCALE", "100")
        row.set_selected(choices.index(current) if current in choices else 0)

        def changed(combo, _param):
            scale = choices[combo.get_selected()]
            write_config("RHINO_SCALE", scale)
            self.toast(f"Rhino's interface is {scale} % from its next start")
        row.connect("notify::selected", changed)
        group.add(row)

        # RHINO_COLORS: with Rhino's dark mode, the menus, message boxes and file dialogs it
        # leaves to Windows follow Windows' colors, which rhino-linux makes dark here.
        colors = [("light", "Light", "Wine's own look"),
                  ("dark", "Dark", "For Rhino's dark mode: menus, message boxes and file dialogs too")]
        colors_row = Adw.ComboRow(title="Windows colors", model=Gtk.StringList.new([c[1] for c in colors]))
        index = 1 if read_config().get("RHINO_COLORS") == "dark" else 0
        colors_row.set_selected(index)
        colors_row.set_subtitle(colors[index][2])

        def colors_changed(combo, _param):
            key, name, subtitle = colors[combo.get_selected()]
            combo.set_subtitle(subtitle)
            write_config("RHINO_COLORS", key)
            self.toast(f"Windows colors are {name.lower()} from Rhino's next start")
        colors_row.connect("notify::selected", colors_changed)
        group.add(colors_row)
        return group

    def versions_group(self, versions):
        """One row per installed Rhino, plus a row to add another version."""
        group = Adw.PreferencesGroup(title="Installed" if len(versions) > 1 else "")
        if len(versions) > 1:
            for v in versions:
                row = Adw.ActionRow(title=rhino_name(v), subtitle=prefix_for(v) if self.expert else "Ready")
                icon = version_icon_path(v)
                if icon:
                    row.add_prefix(Gtk.Image(file=icon, pixel_size=32))
                open_btn = Gtk.Button(label="Open", valign=Gtk.Align.CENTER)
                open_btn.add_css_class("suggested-action")
                open_btn.connect("clicked", lambda _b, v=v: self.on_open_rhino(v))
                row.add_suffix(open_btn)
                row.add_suffix(self.version_menu(v))
                group.add(row)
        missing = [v for v in RHINO_VERSIONS if v not in versions]
        if missing:
            names = sorted(missing, key=int)
            names = ", ".join(names[:-1]) + " or " + names[-1] if len(names) > 1 else names[0]
            add = Adw.ActionRow(title="Install another Rhino version…",
                                subtitle=f"Rhino {names} can be installed next to "
                                         + ("it" if len(versions) == 1 else "them"),
                                activatable=True)
            add.add_prefix(Gtk.Image(icon_name="list-add-symbolic"))
            add.connect("activated", lambda *_: self.on_add_version(missing[0]))
            group.add(add)
        return group

    def version_menu(self, version):
        """Repair or uninstall one version."""
        menu = Gio.Menu()
        menu.append("Repair", f"win.repair-version('{version}')")
        menu.append("Uninstall…", f"win.uninstall-version('{version}')")
        button = Gtk.MenuButton(icon_name="view-more-symbolic", menu_model=menu, valign=Gtk.Align.CENTER,
                                tooltip_text=f"Rhino {version}")
        button.add_css_class("flat")
        return button

    def on_add_version(self, suggested):
        self.installer = None
        self.install_version = suggested
        self.nav.push(self.installer_page())

    def ntsync_group(self):
        group = Adw.PreferencesGroup(
            title="Make Rhino faster",
            description="Your Linux kernel has ntsync, which speeds up Rhino's multithreaded work, but it is "
                        "switched off. Run this command once in a terminal; it asks for your password and "
                        "stays on after a restart. Then restart Rhino.")
        group.add(self.command_row(NTSYNC_COMMAND))
        return group

    def three_d_mouse_group(self, name, command):
        group = Adw.PreferencesGroup(
            title="3D mouse",
            description=f"Rhino can't use your {GLib.markup_escape_text(name)} yet: Linux lets only the administrator read it. "
                        "Run this command once in a terminal; it asks for your password. Then unplug the "
                        "mouse and plug it in again. In Rhino, install the 3Dconnexion plug-in once: "
                        "PlugInManager › Install… › 3dxrhino.rhp in Rhino's Plug-ins folder.")
        group.add(self.command_row(command))
        return group

    def command_row(self, command):
        """A terminal command to read, select or copy."""
        row = Adw.ActionRow(title=command, title_selectable=True, use_markup=False)
        row.add_css_class("monospace")
        copy = Gtk.Button(icon_name="edit-copy-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Copy")
        copy.add_css_class("flat")

        def copied(*_):
            self.get_clipboard().set(command)
            self.toast("Command copied")
        copy.connect("clicked", copied)
        row.add_suffix(copy)
        return row

    def expert_group(self):
        group = Adw.PreferencesGroup(title="Expert", description="Direct access to the Wine environments.")
        wine = wine_path()
        version = run_quiet(wine, "--version").strip() or "not found"
        group.add(Adw.ActionRow(title="Wine runtime", subtitle=f"{version} — {os.path.dirname(os.path.dirname(wine))}"))
        versions = installed_versions() or ["8"]
        if self.tool_version not in versions:
            self.tool_version = versions[0]
        for v in versions:
            prefix = prefix_for(v)
            prefix_row = Adw.ActionRow(title=f"Prefix of {rhino_name(v) or 'Rhino ' + v}", subtitle=prefix, activatable=True)
            prefix_row.add_suffix(Gtk.Image(icon_name="folder-open-symbolic"))
            prefix_row.connect("activated", lambda _r, p=prefix: self.open_path(p))
            group.add(prefix_row)
        if len(versions) > 1:
            chooser = Adw.ComboRow(title="Tools below act on", model=Gtk.StringList.new([rhino_name(v) for v in versions]),
                                   selected=versions.index(self.tool_version))
            chooser.connect("notify::selected", lambda row, _p: setattr(self, "tool_version", versions[row.get_selected()]))
            group.add(chooser)
        tools = [("Wine configuration", lambda *_: self.wine_tool("winecfg")),
                 ("Registry editor", lambda *_: self.wine_tool("regedit")),
                 ("Edit DXVK settings", lambda *_: self.open_path(self.dxvk_conf()))]
        if not IN_FLATPAK:  # the sandbox has no host terminal and no Wine toolchain
            tools += [("Open a terminal in the prefix", self.on_terminal),
                      ("Rebuild Wine from source", self.on_rebuild)]
        for title, cb in tools:
            row = Adw.ActionRow(title=title, activatable=True)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", cb)
            group.add(row)
        return group

    def on_open_rhino(self, version=None, *_):
        versions = installed_versions()
        if version not in RHINO_VERSIONS:
            version = versions[0] if versions else None
        if runtime_outdated():
            self.offer_runtime_update(version)
        else:
            self.open_rhino(version)

    def offer_runtime_update(self, version):
        """Rhino is about to start on the Wine runtime of an older version of the app."""
        dialog = Adw.AlertDialog(heading="Finish updating first?",
                                 body="Rhino on Linux was updated, but its new Windows compatibility layer isn't "
                                      "installed yet. Without it, Rhino doesn't get the latest fixes. "
                                      "If a Rhino is open, close it before you update.")
        dialog.add_response("open", "Open anyway")
        dialog.add_response("update", "Update and open")
        dialog.set_response_appearance("update", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("update")
        dialog.set_close_response("cancel")

        def answered(_dlg, response):
            if response == "update":
                self.update_runtime(then=lambda: self.open_rhino(version))
            elif response == "open":
                self.open_rhino(version)
        dialog.connect("response", answered)
        dialog.present(self)

    def open_rhino(self, version):
        try:
            # RHINO_UPDATE_NOTICE=0: the user was just asked about an outdated runtime
            spawn([launcher()] + (["--version", version] if version else []), start_new_session=True,
                  env=dict(os.environ, RHINO_UPDATE_NOTICE="0"),
                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.toast(f"Opening {rhino_name(version) or 'Rhino'}…")
        except OSError as e:
            self.show_failure("Rhino could not be started", str(e))

    def on_choose_plugin(self, *_):
        dialog = Gtk.FileDialog(title="Choose a Rhino plug-in")
        flt = Gtk.FileFilter(name="Rhino and Grasshopper plug-ins")
        for suffix in PLUGIN_SUFFIXES:
            flt.add_suffix(suffix)
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(flt)
        dialog.set_filters(filters)
        if os.path.isdir(os.path.join(HOME, "Downloads")):
            dialog.set_initial_folder(Gio.File.new_for_path(os.path.join(HOME, "Downloads")))

        def done(dlg, res):
            try:
                self.install_plugin(dlg.open_finish(res).get_path())
            except GLib.Error:
                pass
        dialog.open(self, None, done)

    def install_plugin(self, path, version=None):
        if self.proc is not None:
            self.toast("Please wait until this step finishes")
            return
        if not path or not path.lower().endswith(tuple("." + s for s in PLUGIN_SUFFIXES)):
            self.show_failure("This is not a Rhino plug-in",
                              "Supported files: " + ", ".join("." + s for s in PLUGIN_SUFFIXES))
            return
        versions = installed_versions()
        if not versions:
            self.show_failure("Install Rhino first", "Plug-ins are added to an existing Rhino installation.")
            return
        if version is None and len(versions) > 1:
            dialog = Adw.AlertDialog(heading="Which Rhino?",
                                     body=f"Add {os.path.basename(path)} to which version of Rhino?")
            dialog.add_response("cancel", "Cancel")
            for v in versions:
                dialog.add_response(v, rhino_name(v))
            dialog.set_response_appearance(versions[0], Adw.ResponseAppearance.SUGGESTED)
            dialog.set_close_response("cancel")

            def chosen(dlg, res):
                answer = dlg.choose_finish(res)
                if answer in versions:
                    self.install_plugin(path, answer)
            dialog.choose(self, None, chosen)
            return
        version = version or versions[0]
        name = os.path.basename(path)
        argv = [os.path.join(REPO_DIR, "tools/install-plugin.sh"), "--version", version, path]
        self.run_script("Installing " + name, argv, lambda ok, d: self.plugin_done(ok, d, path, version))
        if name.lower().endswith((".exe", ".msi")):
            self.step_label.set_label("Follow the steps in the installer window")

    def plugin_done(self, ok, detail, path, version=None):
        if ok:
            self.nav.replace([self.home_page()])
            self.toast(os.path.basename(path) + " installed. Restart Rhino to use it.")
        elif self.exit_status == 3:
            self.nav.pop()
            dialog = Adw.AlertDialog(heading="Close Rhino first",
                                     body="Plug-ins are installed while Rhino is closed. Save your work in Rhino, "
                                          "then close it, or let this app close it for you.")
            dialog.add_response("cancel", "Cancel")
            dialog.add_response("close", "Close Rhino and Install")
            dialog.set_response_appearance("close", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_close_response("cancel")

            def chosen(dlg, res):
                if dlg.choose_finish(res) == "close":
                    self.on_stop(then=lambda: self.install_plugin(path, version), version=version)
            dialog.choose(self, None, chosen)
        else:
            self.show_failure("The plug-in was not installed", detail)

    def on_update(self, *_):
        """A newer app release replaces the app itself, which brings its own Wine
        runtime; else install.sh refreshes the runtime this version comes with."""
        current = app_version()

        def checked(release, error):
            if error or not release or not current:
                self.update_runtime()
                return
            version, bundle = release
            if version_tuple(version) <= version_tuple(current):
                self.update_runtime()
            elif IN_FLATPAK:
                self.update_app(version, bundle, current)
            else:
                dialog = Adw.AlertDialog(heading=f"Rhino on Linux {version} is available",
                                         body=f"You have {current}. In the folder you installed it from, run "
                                              "git pull, then ./install.sh")
                dialog.add_response("ok", "OK")
                dialog.present(self)

        self.toast("Checking for updates…")
        in_thread(latest_release, checked)

    def update_runtime(self, then=None):
        def done(ok, detail):
            self.after_maintenance(ok, detail, "Rhino on Linux is up to date")
            if ok and then:
                then()
        self.run_script("Updating", [os.path.join(REPO_DIR, "install.sh"), "-y"], done)

    def update_app(self, version, bundle, current):
        """Update the Flatpak in place through the Flatpak portal, from the repository
        it was installed from. Installs from a bundle of 1.4.1 or older have none, and
        get the new bundle instead, which subscribes them to the repository."""
        def progress(_proxy, _sender, signal, params):
            if signal == "Progress" and params.unpack()[0].get("status", 0) != 0:
                finish(params.unpack()[0])

        def finish(info):
            """status 2: done; 1: nothing to update; 3: failed (or no answer)."""
            if not pending:
                return
            pending.clear()
            monitor.disconnect(handler)
            monitor.call("Close", None, Gio.DBusCallFlags.NONE, -1, None, None)
            status = info.get("status")
            if status == 2:
                self.offer_restart(version)
            elif bundle:
                self.offer_app_update(version, bundle, current)
            else:
                self.show_failure("Rhino on Linux was not updated", info.get("error_message", ""))

        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            portal = Gio.DBusProxy.new_sync(bus, Gio.DBusProxyFlags.NONE, None, "org.freedesktop.portal.Flatpak",
                                            "/org/freedesktop/portal/Flatpak", "org.freedesktop.portal.Flatpak", None)
            path = portal.call_sync("CreateUpdateMonitor", GLib.Variant("(a{sv})", ({},)),
                                    Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
            monitor = Gio.DBusProxy.new_sync(bus, Gio.DBusProxyFlags.NONE, None, "org.freedesktop.portal.Flatpak",
                                             path, "org.freedesktop.portal.Flatpak.UpdateMonitor", None)
            handler = monitor.connect("g-signal", progress)
            pending = [True]
            monitor.call_sync("Update", GLib.Variant("(sa{sv})", ("", {})), Gio.DBusCallFlags.NONE, -1, None)
            # A portal that never answers counts as a failure: the bundle remains.
            GLib.timeout_add_seconds(120, lambda: finish({"status": 3}) and False)
        except GLib.Error:
            if bundle:
                self.offer_app_update(version, bundle, current)
            return
        self.toast(f"Updating Rhino on Linux to {version}…")

    def offer_restart(self, version):
        """The portal installed the new version; this process still runs the old one."""
        dialog = Adw.AlertDialog(heading=f"Rhino on Linux {version} is installed",
                                 body="Restart the app to use it. A Rhino that is open keeps running "
                                      "the previous version until you close it.")
        dialog.add_response("later", "Later")
        dialog.add_response("restart", "Restart")
        dialog.set_response_appearance("restart", Adw.ResponseAppearance.SUGGESTED)

        def chosen(dlg, res):
            if dlg.choose_finish(res) != "restart":
                return
            # The portal starts the newest installed version; it waits for this
            # instance to leave, else it would only bring this window forward.
            try:
                bus = Gio.bus_get_sync(Gio.BusType.SESSION)
                bus.call_sync("org.freedesktop.portal.Flatpak", "/org/freedesktop/portal/Flatpak",
                              "org.freedesktop.portal.Flatpak", "Spawn",
                              GLib.Variant("(ayaaya{uh}a{ss}ua{sv})",
                                           (b"/\0", [b"sh\0", b"-c\0", b"sleep 1; exec rhino-on-linux\0"],
                                            {}, {}, 2, {})),  # 2: FLATPAK_SPAWN_FLAGS_LATEST_VERSION
                              GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, -1, None)
            except GLib.Error as e:
                self.show_failure("Rhino on Linux did not restart", e.message)
                return
            self.get_application().quit()
        dialog.choose(self, None, chosen)

    def offer_app_update(self, version, url, current):
        """Download the new Flatpak and hand it to the software center; once it is
        installed, the new app updates the Wine runtime when it next opens."""
        path = os.path.join(HOME, "Downloads", f"RhinoOnLinux-{version}.flatpak")
        dialog = Adw.AlertDialog(heading=f"Rhino on Linux {version} is available",
                                 body=f"You have {current}. The new version is downloaded to your Downloads folder "
                                      "and opens in your software center: install it there, then open Rhino on "
                                      "Linux again. Your Rhino, plug-ins and settings stay.\n\n"
                                      "If no software center opens, run:\n"
                                      f"flatpak install --user {path.replace(HOME, '~', 1)}")
        dialog.add_response("cancel", "Later")
        dialog.add_response("download", "Download")
        dialog.set_response_appearance("download", Adw.ResponseAppearance.SUGGESTED)

        def download():
            os.makedirs(os.path.dirname(path), exist_ok=True)
            # the release publishes the bundle's SHA-256 next to it
            with urllib.request.urlopen(url + ".sha256", timeout=60) as response:
                expected = response.read().decode().split()[0].lower()
            digest = hashlib.sha256()
            with urllib.request.urlopen(url, timeout=60) as response, open(path + ".part", "wb") as f:
                while chunk := response.read(1 << 20):
                    digest.update(chunk)
                    f.write(chunk)
            if digest.hexdigest() != expected:
                os.unlink(path + ".part")
                raise RuntimeError("the download doesn't match its published checksum; try again later")
            os.replace(path + ".part", path)

        def downloaded(_result, error):
            if error:
                self.show_failure("The new version was not downloaded", str(error))
            else:
                self.open_path(path)

        def chosen(dlg, res):
            if dlg.choose_finish(res) == "download":
                self.toast(f"Downloading Rhino on Linux {version}…")
                in_thread(download, downloaded)
        dialog.choose(self, None, chosen)

    def on_repair(self, *_):
        self.repair(installed_versions())

    def repair(self, versions):
        """deploy-rhino.sh for each version in turn."""
        deploy = os.path.join(REPO_DIR, "tools/deploy-rhino.sh")
        precompile = os.path.join(REPO_DIR, "tools/rhino-precompile.py")
        # paths as arguments, never pasted into the script: a prefix may hold " or $.
        # Repair also puts back Rhino's own .NET assemblies if they were precompiled
        # (Prepare for a smooth start precompiles them again).
        # The busy check comes before the undo, which swaps Rhino's assemblies; a failed
        # undo still lets the rest of the repair run, then the repair reports a failure.
        script = ('deploy=$1 wine=$2 precompile=$3; . "$4"; shift 4; rc=0; while [ $# -gt 0 ]; do '
                  'if [ -d "$1/drive_c" ] && rhino_prefix_busy "$1" "$wine"; then '
                  'echo "Rhino is running in $1. Save your work, close Rhino, then try again." >&2; exit 3; fi; '
                  'if [ "$2" != 7 ] && [ -d "$1/drive_c" ]; then '
                  'python3 "$precompile" --prefix "$1" --version "$2" --undo || rc=1; fi; '
                  '"$deploy" --prefix "$1" --wine "$wine" --version "$2" || exit; shift 2; done; exit $rc')
        argv = ["bash", "-c", script, "bash", deploy, wine_path(), precompile,
                os.path.join(REPO_DIR, "tools", "rhino-versions.sh")]
        for v in versions:
            argv += [prefix_for(v), v]
        names = " and ".join(rhino_name(v) for v in versions) or "Rhino"
        self.run_script("Repairing " + names, argv, lambda ok, d: self.after_maintenance(ok, d, "Repair finished"))

    def on_rebuild(self, *_):
        self.run_script("Building Wine", [os.path.join(REPO_DIR, "install.sh"), "-y", "--build-wine"],
                        lambda ok, d: self.after_maintenance(ok, d, "Wine was rebuilt"))

    def after_maintenance(self, ok, detail, message):
        if ok:
            self.nav.replace([self.home_page()])
            self.toast(message)
        else:
            self.show_failure("That did not work", detail)

    def on_stop(self, *_, then=None, version=None):
        """rhino-linux --stop (one version's Rhino, or all); then() once it is closed."""
        argv = [launcher(), "--stop"] + (["--version", version] if version else [])

        # in a thread: stopping can take up to a minute, and the window must not freeze
        def stop():
            return subprocess.run(argv, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=90).returncode

        def done(rc, error):
            if error is not None or rc:
                self.show_failure("Rhino could not be closed",
                                  "Close Rhino from its own window, then try again." +
                                  (f"\n\n{error}" if error is not None else ""))
                return
            if then:
                then()
            else:
                self.toast("Rhino is closed")
        in_thread(stop, done)

    def uninstall_targets(self, version=None):
        """Only paths this project created: Wine prefixes, our runtime, our files.
        With a version, only that version's prefix. A prefix that isn't ours stays,
        without Rhino's program folder."""
        data = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share"))
        prefixes = {prefix_for(v) for v in ([version] if version else RHINO_VERSIONS)}
        if not version:
            prefixes.add(legacy_prefix())
        elif not own_prefix(prefix_for(version)):
            pass  # only Rhino's folder goes: another version there can stay
        elif any(prefix_for(v) == prefix_for(version) for v in RHINO_VERSIONS if v != version and v in installed_versions()):
            prefixes = set()  # an old shared prefix also holds another version: keep it
        targets = sorted(p for p in prefixes if own_prefix(p) and os.path.isdir(os.path.join(p, "drive_c")))
        folders = []
        for p in sorted(p for p in prefixes if not own_prefix(p)):
            # Rhino's folder only, wherever the prefix is: safe_targets is for whole folders
            folders += rhino_folders(p, [v for v in ([version] if version else RHINO_VERSIONS) if prefix_for(v) == p])
        if version:
            return folders + self.safe_targets(targets + menu_files(version) if targets or folders else [])
        runtime = os.path.dirname(os.path.dirname(wine_path()))
        if os.path.exists(os.path.join(runtime, ".rhino-linux-runtime")) or os.path.basename(runtime) == "wine-rhino":
            targets.append(runtime)
        cache = os.environ.get("XDG_CACHE_HOME", os.path.join(HOME, ".cache"))
        targets += [os.path.join(data, "rhino-linux"), CONFIG_DIR, os.path.join(cache, "rhino-linux")]
        targets += [f for v in RHINO_VERSIONS for f in menu_files(v)]
        if IN_FLATPAK:
            # The sandbox's own cache: Wine Mono/Gecko and DXVK's shader cache.
            # Nothing outside ~/.var/app: HOME is the real home folder here.
            targets += [os.path.join(cache, "wine"), os.path.join(cache, "dxvk")]
        else:
            apps = os.path.join(data, "applications")
            targets += [os.path.join(HOME, ".local/bin", n) for n in ("rhino-linux", "rhino-9", "rhino-8", "rhino-7")]
            targets += [os.path.join(apps, n) for n in ("rhino-linux.desktop", "rhino-9.desktop", "io.github.jabern.RhinoOnLinux.desktop")]
            targets += [os.path.join(data, "mime/packages/io.github.jabern.RhinoOnLinux.xml"),
                        os.path.join(data, "icons/hicolor/256x256/apps/rhino9.png")]
        return folders + self.safe_targets(targets)

    @staticmethod
    def safe_targets(targets):
        safe = []
        for t in targets:
            real = os.path.realpath(t)
            if os.path.lexists(t) and real.startswith(HOME + os.sep) and real != HOME:
                safe.append(t)
        return safe

    def on_uninstall(self, *_, version=None):
        versions = installed_versions()
        if version is None and len(versions) > 1:
            dialog = Adw.AlertDialog(heading="Uninstall which Rhino?",
                                     body="Remove one version, or every version together with this app's files.")
            dialog.add_response("cancel", "Cancel")
            for v in versions:
                dialog.add_response(v, rhino_name(v))
            dialog.add_response("all", "Everything")
            dialog.set_response_appearance("all", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_close_response("cancel")

            def picked(dlg, res):
                answer = dlg.choose_finish(res)
                if answer == "all":
                    self.confirm_uninstall(None)
                elif answer in versions:
                    self.confirm_uninstall(answer)
            dialog.choose(self, None, picked)
            return
        self.confirm_uninstall(version)

    def confirm_uninstall(self, version):
        targets = self.uninstall_targets(version)
        if version and not targets:
            self.show_failure(f"{rhino_name(version)} shares its environment with another version",
                              "It was installed with an older release of this app, in the same Windows environment as "
                              "another Rhino. Use Rhino's own uninstaller (Windows Settings) or uninstall everything.")
            return
        what = rhino_name(version) if version else "Rhino"
        others = sorted({p for p in (prefix_for(v) for v in ([version] if version else RHINO_VERSIONS)) if not own_prefix(p)})
        body = f"This removes {what}, its settings and the Windows environment it runs in:\n\n"
        if others:
            body = f"This removes {what}:\n\n"
        body += "\n".join(targets) + "\n\nYour own models in Documents are not touched."
        if others:
            body += "\n\nThis Wine folder can hold other programs, so it stays, with Rhino's settings:\n" + "\n".join(others)
        dialog = Adw.AlertDialog(heading=f"Uninstall {what}?", body=body)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("remove", "Uninstall")
        dialog.set_response_appearance("remove", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_close_response("cancel")

        def chosen(dlg, res):
            if dlg.choose_finish(res) != "remove":
                return

            def removed(_result, error):
                if version and error is None:
                    left = [t for t in targets if os.path.isdir(t)]
                    if left:
                        error = "Could not remove " + ", ".join(left)
                    elif others:
                        forget_prefix(version)
                self.show_start()
                if error is None:
                    self.toast(f"{what} was uninstalled")
                else:
                    self.show_failure(f"{what} was not fully uninstalled", str(error))
            # Rhino closed first, then the files go, off the window's thread (many GB)
            self.on_stop(then=lambda: (self.toast(f"Removing {what}…"),
                                       in_thread(lambda: self.remove_targets(targets), removed)),
                         version=version)
        dialog.choose(self, None, chosen)

    @staticmethod
    def remove_targets(targets):
        for t in targets:
            if os.path.isdir(t) and not os.path.islink(t):
                shutil.rmtree(t, ignore_errors=True)
            else:
                try:
                    os.unlink(t)
                except OSError:
                    pass
        if not IN_FLATPAK:
            run_quiet("update-mime-database", os.path.join(DATA_HOME, "mime"))
            run_quiet("update-desktop-database", os.path.join(DATA_HOME, "applications"))

    def dxvk_conf(self):
        data = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share"))
        return os.path.join(data, "rhino-linux/dxvk-rhino.conf")

    def open_path(self, path):
        Gtk.FileLauncher(file=Gio.File.new_for_path(path)).launch(self, None, None, None)

    def tool_prefix(self):
        versions = installed_versions()
        version = self.tool_version if self.tool_version in versions else (versions[0] if versions else "8")
        return prefix_for(version)

    def wine_tool(self, tool):
        prefix = self.tool_prefix()
        env = dict(os.environ, WINEPREFIX=prefix)
        cmd = [wine_path(), tool]
        if IN_FLATPAK and os.path.isdir(prefix):
            # Rhino may run in another instance of the Flatpak, where Wine refuses programs of this one
            cmd = [sys.executable, os.path.join(REPO_DIR, "tools", "rhino-broker.py"), "join", prefix, "--"] + cmd
        spawn(cmd, env=env, start_new_session=True,
              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def on_terminal(self, *_):
        prefix = self.tool_prefix()
        env = dict(os.environ, WINEPREFIX=prefix,
                   PATH=os.path.dirname(wine_path()) + os.pathsep + os.environ.get("PATH", ""))
        for term in (os.environ.get("TERMINAL"), "kgx", "gnome-terminal", "konsole", "xfce4-terminal", "xterm"):
            if term and shutil.which(term):
                spawn([term], cwd=prefix, env=env, start_new_session=True)
                return
        self.toast("No terminal application found")

    def on_report(self, *_):
        lines = ["Rhino on Linux problem report", ""]
        lines += ["== System", run_quiet("uname", "-sr").strip(),
                  run_quiet("sh", "-c", ". /etc/os-release; echo $PRETTY_NAME").strip(),
                  "session: " + os.environ.get("XDG_SESSION_TYPE", "?") + " / " + os.environ.get("XDG_CURRENT_DESKTOP", "?")]
        lines += ["", "== Graphics"] + [l for l in run_quiet("vulkaninfo", "--summary").splitlines()
                                         if re.search(r"deviceName|driverName|driverInfo|apiVersion", l)]
        lines += ["", "== Wine", run_quiet(wine_path(), "--version").strip(), "ntsync: " + ntsync_state()]
        lines += [f"Rhino {v}: " + (f"{rhino_name(v)} in {prefix_for(v)}" if v in installed_versions() else "not installed")
                  for v in RHINO_VERSIONS]
        if self.log_lines:
            lines += ["", "== Last setup output"] + self.log_lines[-200:]
        path = os.path.join(HOME, "rhino-on-linux-report.txt")
        with open(path, "w") as f:
            f.write("\n".join(lines) + "\n")
        self.toast("Report saved to your home folder")
        self.open_path(os.path.dirname(path))

    def on_expert(self, action, value):
        action.set_state(value)
        self.expert = value.get_boolean()
        self.save_expert()
        if self.proc is None:
            self.show_start()

    def on_about(self, *_):
        about = Adw.AboutDialog(application_name="Rhino on Linux", developer_name="Rhino on Linux contributors",
                                version=app_version() or "",
                                website="https://github.com/Jabern/rhino-linux",
                                issue_url="https://github.com/Jabern/rhino-linux/issues",
                                license_type=Gtk.License.MIT_X11,
                                comments="Sets up and launches McNeel Rhinoceros with Wine and DXVK. "
                                         "Not affiliated with Robert McNeel &amp; Associates.")
        about.add_acknowledgement_section("Built on", [
            "Wine https://www.winehq.org",
            "DXVK by Philip Rebohle and contributors https://github.com/doitsujin/dxvk",
            "Zink, Mesa's OpenGL on Vulkan, by Erik Faye-Lund, Mike Blumenkrantz and the Mesa contributors https://docs.mesa3d.org/drivers/zink.html",
            "nvidia-libs by SveSop https://github.com/SveSop/nvidia-libs",
        ])
        about.present(self)

    def do_close_request(self):
        if self.proc is not None:
            self.toast("Wait until this step finishes, or click Cancel")
            return True
        return False


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)

    def do_startup(self):
        Adw.Application.do_startup(self)
        # libadwaita's look is designed around the Adwaita icons; other themes
        # often lack the symbolic icons this app uses.
        if any(os.path.isdir(os.path.join(d, "icons/Adwaita")) for d in GLib.get_system_data_dirs()):
            Gtk.Settings.get_default().set_property("gtk-icon-theme-name", "Adwaita")

    def do_activate(self):
        if not self.props.active_window and installed_versions():
            refresh_menu_entries()
        win = self.props.active_window or Window(self)
        win.present()

    def do_open(self, files, n_files, hint):
        """A plug-in file opened from the file manager: install it."""
        self.activate()
        if files:
            self.props.active_window.install_plugin(files[0].get_path())


if __name__ == "__main__":
    # The window class follows the program name; the app id makes it match the
    # app's menu entry, so the taskbar shows the app's icon.
    GLib.set_prgname(APP_ID)
    sys.exit(App().run(sys.argv))
