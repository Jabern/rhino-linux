#!/usr/bin/env python3
"""Runs Rhino for tools/rhino-linux and opens the crash window if it crashed.

  rhino-watch.py --prefix P --version 9 --rhino-dir DIR --launcher PATH -- COMMAND...

Passes the command's output on, and keeps the start and the end of it for the report. A
normal exit, --stop or a killed Wine opens nothing: only a crash file or dump of this run
counts, or Wine's own crash output if Rhino also failed. RHINO_CRASH_WINDOW=0 turns this off (the tests do).
"""
import argparse, base64, collections, importlib.util, json, os, re, signal, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(os.path.realpath(__file__)).parent
HEAD, TAIL = 300, 3000


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def quiet(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def file_version(exe):
    """FileVersion from an .exe's version resource."""
    try:
        m = re.search(rb"F\0i\0l\0e\0V\0e\0r\0s\0i\0o\0n\0(?:\0\0)+((?:[0-9.]\0)+)", Path(exe).read_bytes())
        return m.group(1).decode("utf-16-le") if m else "?"
    except OSError:
        return "?"


def app_version():
    app = "io.github.jabern.RhinoOnLinux.metainfo.xml"
    for f in (HERE.parent.parent / "metainfo" / app, HERE.parent / "flatpak" / app, HERE / app):
        if f.exists():
            m = re.search(r'<release version="([\d.]+)"', f.read_text())
            if m:
                return m.group(1)
    return "?"


def facts(a, wine):
    env = os.environ
    gpus = [l.split("\t", 1)[1] for l in quiet(sys.executable, "-I", str(HERE / "list-gpus.py")).splitlines() if "\t" in l]
    webview = env.get("RHINO_WEBVIEW") or "native"
    wv = Path(wine).parent.parent / "lib/wine-webview2/version"
    return {"Rhino": file_version(Path(a.rhino_dir) / "Rhino.exe"),
            "Rhino on Linux": app_version() + (" (Flatpak)" if env.get("FLATPAK_ID") else ""),
            "Wine": quiet(wine, "--version") or "?",
            "WebView2": "none (Rhino 7)" if a.version == "7" else "Microsoft Edge" if webview == "edge" else
                        "WebView2-Linux, Chromium " + (wv.read_text().strip() if wv.exists() else "?"),
            "WPF drawing": "software" if a.version == "7" else env.get("RHINO_WPF") or "GPU",
            "OpenGL": env.get("RHINO_GL") or "driver",
            "Graphics": "; ".join(gpus) or "?",
            "System": quiet("sh", "-c", "f=/run/host/os-release; [ -f $f ] || f=/etc/os-release; . $f; echo $PRETTY_NAME") +
                      ", Linux " + os.uname().release,
            "Desktop": "%s, %s" % (env.get("XDG_CURRENT_DESKTOP", "?"), env.get("XDG_SESSION_TYPE", "?"))}


def has_zink():
    """As find_zink in tools/rhino-linux."""
    return any(Path(j).exists() for j in ("/usr/lib/x86_64-linux-gnu/GL/glvnd/egl_vendor.d/50_mesa.json",
                                          "/usr/share/glvnd/egl_vendor.d/50_mesa.json", "/etc/glvnd/egl_vendor.d/50_mesa.json")) and \
        any(Path(d, "zink_dri.so").exists() for d in ("/usr/lib/x86_64-linux-gnu/GL/default/lib/dri", "/usr/lib/x86_64-linux-gnu/dri",
                                                      "/usr/lib64/dri", "/usr/lib/dri"))


def start_env(packed):
    """The environment the launcher was started with. A restart needs that one: the
    launcher's own additions (WINEDLLOVERRIDES, Zink's variables) would undo the fallback."""
    env = dict(e.split("=", 1) for e in base64.b64decode(packed).decode("utf-8", "surrogateescape").split("\0") if "=" in e)
    for key in ("RHINO_BROKER_CHILD", "RHINO_BROKER_CANCEL", "RHINO_RUNSCRIPT", "RHINO_START_ENV"):
        env.pop(key, None)
    return env


def fallback(part, a, prefix, evidence=""):
    """What to restart Rhino with: {"env": {...}, "label": ...}, or None when there is
    nothing else to try or it is in use already."""
    env = os.environ
    edge = next(Path(prefix).glob("drive_c/Program Files (x86)/Microsoft/EdgeWebView*/Application/*/msedgewebview2.exe"), None)
    if part == "webview" and a.version != "7" and env.get("RHINO_WEBVIEW") != "edge" and \
            env.get("RHINO_WEBVIEW2") != "0" and edge:
        return {"env": {"RHINO_WEBVIEW": "edge"}, "label": "Microsoft's WebView2"}
    if part == "wpf" and a.version != "7" and env.get("RHINO_WPF") != "software":
        return {"env": {"RHINO_WPF": "software"}, "label": "software drawing"}
    if part == "graphics" and a.version in ("7", "8") and re.search("opengl|nvoglv|libGL|nvidia-gl|radeonsi|zink", evidence, re.I):
        if env.get("RHINO_GL") == "zink":
            return {"env": {"RHINO_GL": ""}, "label": "the graphics driver's OpenGL"}
        if has_zink():
            return {"env": {"RHINO_GL": "zink"}, "label": "Mesa's OpenGL (Zink)"}
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--prefix", "--version", "--rhino-dir", "--launcher"):
        ap.add_argument(name, required=True)
    ap.add_argument("command", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    command = a.command[1:] if a.command[:1] == ["--"] else a.command
    packed = os.environ.pop("RHINO_START_ENV", "")
    since = time.time()
    head, tail = [], collections.deque(maxlen=TAIL)
    child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def pump():
        for line in child.stdout:
            (head if len(head) < HEAD else tail).append(line)
            try:
                while line:
                    line = line[os.write(1, line):]
            except OSError:
                pass        # nobody reads our output; keep emptying Rhino's
    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    stopped = []

    def forward(n, _frame):
        stopped.append(n)
        if child.poll() is None:
            child.send_signal(n)
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, forward)
    status = child.wait()
    ended = time.time()
    reader.join(0.3)        # the last lines; wineserver and helpers may keep the pipe open
    code = status if status >= 0 else 128 - status
    try:
        state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "rhino-linux"
        state.mkdir(parents=True, exist_ok=True)
        log = state / ("rhino-%s.log" % a.version)
        with open(os.open(log, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(b"".join(head + ([b"...\n"] if len(tail) == TAIL else []) + list(tail)))
        cr = load("crash_report", "rhino-crash-report.py")
        res = cr.analyse(a.prefix, log, since, -stopped[0] if stopped else status, ended, state)
        if not res["crashed"]:
            return code
        info = facts(a, command[0])
        info["Exit status"] = str(status)
        res.update(title=cr.redact(cr.title_of(res, info)), report=cr.report(res, info, cr.read(log)),
                   issue_url=cr.issue_url(res, info), version=a.version, launcher=a.launcher,
                   fallback=fallback(res["part"], a, a.prefix, res["evidence"]))
        print("rhino-linux: Rhino crashed (%s)" % cr.NAMES[res["part"]], file=sys.stderr)
        if not importlib.util.find_spec("gi"):
            text = state / "crash-report.txt"
            text.write_text(res["report"])
            print("rhino-linux: the report is in %s" % text, file=sys.stderr)
            return code
        fd, out = tempfile.mkstemp(prefix="crash-", suffix=".json", dir=state)     # the window removes it
        with open(fd, "w") as f:
            f.write(json.dumps({k: v for k, v in res.items() if k not in ("crash", "fault")}))
        subprocess.Popen([sys.executable, str(HERE / "rhino-crash-window.py"), out], start_new_session=True,
                         env=start_env(packed) if packed else None,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:      # the report must never be what fails for the user
        print("rhino-linux: no crash report: %s" % e, file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
