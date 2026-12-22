#!/usr/bin/env python3
"""The window after a crash of Rhino: rhino-crash-window.py CRASH.json (from rhino-watch.py).
Restart, with a fallback for the part that crashed if there is one, and report on GitHub or
save the report. Nothing is sent by itself: GitHub shows the filled-in issue first."""
import json, os, subprocess, sys

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

APP_ID = "io.github.jabern.RhinoOnLinux"
CONFIG_KEYS = {"RHINO_WEBVIEW", "RHINO_WPF", "RHINO_GL"}
WHAT = {"webview": "its web panels crashed", "wpf": "its panels and windows could not be drawn",
        "graphics": "its 3D graphics crashed", "unknown": "of a problem we could not place"}


class Window(Adw.ApplicationWindow):
    def __init__(self, app, crash):
        super().__init__(application=app, title="Rhino crashed", default_width=520)
        self.crash = crash
        self.fix = crash.get("fallback")
        name = "Rhino %s" % crash["version"]
        why = ("the plug-in %s crashed" % crash["plugin"]) if crash["part"] == "plugin" else WHAT[crash["part"]]
        maybe = "" if crash["sure"] or crash["part"] == "unknown" else "probably "
        text = "It closed %sbecause %s." % (maybe, why) if crash["part"] != "unknown" else "It closed because %s." % why
        if self.fix:
            text += " Restarting with %s should avoid it." % self.fix["label"]
        elif crash["part"] == "plugin":
            text += " Updating the plug-in, or turning it off in Rhino's options, may help."

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=6, margin_bottom=24,
                      margin_start=24, margin_end=24)
        title = Gtk.Label(label=name + " crashed", wrap=True)
        title.add_css_class("title-1")
        body = Gtk.Label(label=text, wrap=True, justify=Gtk.Justification.CENTER)
        box.append(title)
        box.append(body)
        restart = "Restart with %s" % self.fix["label"] if self.fix else "Restart Rhino"
        box.append(self.button(restart + " and report", lambda *_: (self.report(), self.restart()), "suggested-action"))
        row = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        row.append(self.button("Only restart", lambda *_: self.restart()))
        row.append(self.button("Report on GitHub", lambda *_: self.report()))
        row.append(self.button("Save the report…", self.save))
        box.append(row)
        self.keep = Gtk.CheckButton(label="Always use %s from now on" % self.fix["label"], halign=Gtk.Align.CENTER) if self.fix else None
        if self.keep:
            box.append(self.keep)
        note = Gtk.Label(label="GitHub shows you the report before you send it, and needs an account. Your name, email "
                               "address and file names are taken out.", wrap=True, justify=Gtk.Justification.CENTER)
        note.add_css_class("dim-label")
        box.append(note)
        view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text(crash["report"])
        scroll = Gtk.ScrolledWindow(child=view, min_content_height=220)
        box.append(Gtk.Expander(label="See the report", child=scroll))

        self.toasts = Adw.ToastOverlay(child=box)
        bar = Adw.ToolbarView(content=self.toasts)
        bar.add_top_bar(Adw.HeaderBar(show_title=False))
        self.set_content(bar)

    @staticmethod
    def button(label, cb, css=None):
        b = Gtk.Button(label=label, halign=Gtk.Align.CENTER)
        b.add_css_class("pill" if css else "flat")
        if css:
            b.add_css_class(css)
        b.connect("clicked", cb)
        return b

    def report(self):
        Gtk.UriLauncher(uri=self.crash["issue_url"]).launch(self, None, self.reported)

    def reported(self, launcher, result):
        try:
            launcher.launch_finish(result)
        except GLib.Error:
            self.toasts.add_toast(Adw.Toast(title="No browser opened. Save the report instead."))

    def restart(self):
        env = dict(os.environ)
        for key in CONFIG_KEYS:     # what this start used isn't a choice for the next one
            env.pop(key, None)
        if self.fix:
            env.update(self.fix["env"])
            if self.keep.get_active():
                self.save_setting()
        subprocess.Popen([self.crash["launcher"], "--version", self.crash["version"]], env=env, start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        GLib.timeout_add(1500, self.close)     # the browser may still be opening

    def save_setting(self):
        """As rhino_config_set does: KEY="VALUE", every other line kept."""
        path = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "rhino-linux/config")
        try:
            with open(path) as f:
                lines = f.readlines()
        except OSError:
            lines = ["# Rhino on Linux configuration\n"]
        for key, value in self.fix["env"].items():
            lines = [l for l in lines if not l.startswith(key + "=")]
            if value:
                lines.append('%s="%s"\n' % (key, value))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w") as f:
            f.writelines(lines)
        os.replace(path + ".tmp", path)

    def save(self, *_):
        Gtk.FileDialog(title="Save the report", initial_name="rhino-crash-report.txt").save(self, None, self.saved)

    def saved(self, dialog, result):
        try:
            path = dialog.save_finish(result).get_path()
        except GLib.Error:
            return      # cancelled
        try:
            with open(path, "w") as f:
                f.write(self.crash["report"])
            self.toasts.add_toast(Adw.Toast(title="Report saved"))
        except OSError as e:
            self.toasts.add_toast(Adw.Toast(title="Not saved: %s" % e.strerror))


def main():
    with open(sys.argv[1]) as f:
        crash = json.load(f)
    app = Adw.Application(application_id=APP_ID + ".Crash", flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.connect("activate", lambda a: Window(a, crash).present())
    return app.run([])


if __name__ == "__main__":
    sys.exit(main())
