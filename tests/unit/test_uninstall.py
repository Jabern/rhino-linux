#!/usr/bin/env python3
"""Uninstalling never removes a Wine prefix that isn't Rhino on Linux's own: one from a
WINEPREFIX in the profile or --prefix can hold other programs. Needs no GTK."""
import importlib.util, os, sys, tempfile, types, unittest
from pathlib import Path


class Stub(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return type(name, (), {})


gi = Stub("gi"); gi.require_version = lambda *a: None; gi.repository = Stub("gi.repository")
for name in ("Adw", "Gdk", "Gio", "GLib", "Gtk"):
    setattr(gi.repository, name, Stub(name))
sys.modules.update({"gi": gi, "gi.repository": gi.repository})
TMP = tempfile.TemporaryDirectory()
HOME = TMP.name
os.environ.update(HOME=HOME, XDG_DATA_HOME=HOME + "/data", XDG_CONFIG_HOME=HOME + "/cfg", XDG_CACHE_HOME=HOME + "/cache")
os.environ.pop("FLATPAK_ID", None)
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("app", Path(__file__).resolve().parents[2] / "tools/rhino-on-linux.py")
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)


def rhino(prefix, name):
    os.makedirs(f"{prefix}/drive_c/Program Files/{name}/System", exist_ok=True)
    open(f"{prefix}/drive_c/Program Files/{name}/System/Rhino.exe", "w").close()


class Uninstall(unittest.TestCase):
    def targets(self, version=None):
        window = types.SimpleNamespace(safe_targets=app.Window.safe_targets)
        return app.Window.uninstall_targets(window, version)

    def setUp(self):
        self.other = HOME + "/.wine"
        rhino(self.other, "Rhino 7"); rhino(self.other, "Rhino 8"); os.makedirs(self.other + "/drive_c/Program Files/Other", exist_ok=True)
        rhino(HOME + "/.wine-rhino9", "Rhino 9")
        app.write_config("RHINO_PREFIX_7", self.other); app.write_config("RHINO_PREFIX_8", self.other)

    def test_one_version(self):
        targets = self.targets("7")
        self.assertIn(self.other + "/drive_c/Program Files/Rhino 7", targets)
        self.assertNotIn(self.other, targets)
        self.assertFalse([t for t in targets if "Rhino 8" in t or "Other" in t])

    def test_everything(self):
        targets = self.targets()
        self.assertNotIn(self.other, targets)
        self.assertIn(self.other + "/drive_c/Program Files/Rhino 7", targets)
        self.assertIn(self.other + "/drive_c/Program Files/Rhino 8", targets)
        self.assertIn(HOME + "/.wine-rhino9", targets)

    def test_other_rhinos_there_stay(self):
        app.write_config("RHINO_PREFIX_8", "")
        rhino(HOME + "/.wine-rhino8", "Rhino 8")
        targets = self.targets()
        self.assertIn(HOME + "/.wine-rhino8", targets)
        self.assertNotIn(self.other + "/drive_c/Program Files/Rhino 8", targets)

    def test_prefix_outside_home(self):
        with tempfile.TemporaryDirectory() as out:
            rhino(out + "/wine", "Rhino 7")
            app.write_config("RHINO_PREFIX_7", out + "/wine")
            targets = self.targets("7")
            self.assertEqual([t for t in targets if t.startswith(out)], [out + "/wine/drive_c/Program Files/Rhino 7"])
            app.Window.remove_targets(targets)
            self.assertTrue(os.path.isdir(out + "/wine/drive_c"))
            app.forget_prefix("7")
            self.assertEqual(app.prefix_for("7"), HOME + "/.wine-rhino7")

    def test_forget_legacy_key(self):
        app.write_config("RHINO_PREFIX", HOME + "/elsewhere"); app.write_config("RHINO_PREFIX_8", "")
        app.forget_prefix("7")
        self.assertEqual(app.legacy_prefix(), HOME + "/.wine-rhino")

    def test_own_prefix_goes_whole(self):
        self.assertIn(HOME + "/.wine-rhino9", self.targets("9"))


if __name__ == "__main__":
    unittest.main()
