#!/usr/bin/env python3
"""tools/rhino-crash-report.py: which part crashed, and nothing private in the report."""
import importlib.util, os, tempfile, time, unittest, urllib.parse
from pathlib import Path

spec = importlib.util.spec_from_file_location("cr", Path(__file__).resolve().parents[2] / "tools/rhino-crash-report.py")
cr = importlib.util.module_from_spec(spec); spec.loader.exec_module(cr)

WEBVIEW = """[ERROR] FATAL UNHANDLED EXCEPTION: System.ArgumentException: WebView2 was already initialized with a different CoreWebView2Environment.
   at Microsoft.Web.WebView2.Wpf.WebView2.EnsureCoreWebView2Async(CoreWebView2Environment environment)
   at Eto.Wpf.Forms.Controls.WebView2Handler.OnInitializeWebView2Async()
"""
WPF = """[ERROR] FATAL UNHANDLED EXCEPTION: System.Runtime.InteropServices.COMException (0x88980406): Exception from HRESULT: 0x88980406
   at System.Windows.Media.Composition.DUCE.Channel.SyncFlush()
   at System.Windows.Interop.HwndTarget.UpdateWindowSettings(Boolean enableRenderTarget)
"""
PLUGIN = """[ERROR] FATAL UNHANDLED EXCEPTION: System.NullReferenceException: Object reference not set
   at AcmeTools.Walls.Build(RhinoDoc doc)
   at Rhino.Commands.Command.OnRunCommand()
"""
FAULT_GL = """fixme: noise
wine: Unhandled page fault on read access to 0000000000000000 at address 00006FFFF1234567 (thread 0128), starting debugger...
Backtrace:
=>0 0x006ffff1234567 in nvoglv64 (+0x1234567)
  1 0x006ffff0000000 in rhinocore (+0x10)
Modules:
PE 0 d3d11
"""


class CrashReport(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.p = Path(self.t.name)
        self.desk = self.p / "drive_c/users/jane/Desktop"; self.desk.mkdir(parents=True)
        self.log = self.p / "rhino.log"; self.log.write_text("fixme: nothing\n")
        self.since = time.time() - 5

    def tearDown(self): self.t.cleanup()

    def run_with(self, crash=None, log=None, status=0, claims=None):
        if crash: (self.desk / "RhinoDotNetCrash.txt").write_text(crash)
        if log: self.log.write_text(log)
        return cr.analyse(self.p, self.log, self.since, status, claims=claims)

    def test_parts(self):
        r = self.run_with(WEBVIEW); self.assertEqual((r["part"], r["sure"]), ("webview", True))
        r = self.run_with(WPF); self.assertEqual((r["part"], r["sure"]), ("wpf", True))
        r = self.run_with(PLUGIN); self.assertEqual((r["part"], r["plugin"]), ("plugin", "AcmeTools"))

    def test_wine_fault_is_a_guess(self):
        r = self.run_with(log=FAULT_GL, status=5); self.assertEqual((r["part"], r["sure"]), ("graphics", False))

    def test_module_list_is_not_evidence(self):
        r = self.run_with(log="wine: Unhandled page fault\n=>0 0x1 in rhinocore (+0x1)\nModules:\nPE d3d11\nPE webview2loader\n", status=5)
        self.assertEqual((r["crashed"], r["part"]), (True, "unknown"))

    def test_normal_exit_and_old_crash_file(self):
        self.assertFalse(self.run_with()["crashed"])
        f = self.desk / "RhinoDotNetCrash.txt"; f.write_text(WEBVIEW); os.utime(f, (1, 1))
        self.assertFalse(self.run_with()["crashed"])

    def test_not_a_crash(self):
        self.assertFalse(self.run_with(log=FAULT_GL)["crashed"])        # a helper crashed, Rhino exited normally
        for line in ("Gtk-CRITICAL **: gtk_x: assertion 'GTK_IS_WIDGET (widget)' failed",
                     "RhinoCode: Unhandled exception in user script"):
            self.assertFalse(self.run_with(log=line + "\n", status=1)["crashed"], line)
        self.run_with(WEBVIEW)
        f = self.desk / "RhinoDotNetCrash.txt"; old = time.time() - 3600; os.utime(f, (old, old)); self.since = old - 60
        self.assertFalse(self.run_with()["crashed"])                    # Rhino went on for an hour after it

    def test_one_crash_counts_once(self):
        self.assertTrue(self.run_with(WEBVIEW, claims=self.p)["crashed"])
        self.assertFalse(self.run_with(claims=self.p)["crashed"])

    def test_two_rhinos_and_a_killed_one(self):
        f = self.desk / "RhinoDotNetCrash.txt"
        self.run_with(WEBVIEW); old = time.time() - 60; os.utime(f, (old, old)); self.since = old - 60
        self.assertFalse(self.run_with(claims=self.p)["crashed"])               # the other one, closed normally
        self.assertTrue(self.run_with(status=3, claims=self.p)["crashed"])      # the one that crashed
        f.unlink()
        self.assertFalse(self.run_with(log=FAULT_GL, status=-9)["crashed"])     # killed, after a helper's crash
        self.assertFalse(self.run_with(log=FAULT_GL + "x\n" * 500, status=1)["crashed"])

    def test_plugin_before_what_called_it(self):
        r = self.run_with("[ERROR] X: System.Exception: no\n   at Acme.Panel.Show()\n   at System.Windows.Interop.HwndTarget.Foo()\n")
        self.assertEqual((r["part"], r["plugin"], r["sure"]), ("plugin", "Acme", True))
        r = self.run_with("[ERROR] X: System.Exception: no\n   at Microsoft.Web.WebView2.Core.Y()\n   at Acme.Panel.Show()\n")
        self.assertEqual((r["part"], r["plugin"], r["sure"]), ("webview", "Acme", False))
        for own in ("RhinoCodePlatform.X.Y", "ZooClient.A", "IronPython.B", "Newtonsoft.Json.C", "GhPython.D", "Xceed.E"):
            self.assertEqual(self.run_with("[ERROR] X: System.Exception: no\n   at %s()\n" % own)["part"], "unknown", own)

    def test_nothing_private(self):
        private = ("jane", "doe", "secret", "client", "villa", "acme", "smith", "brien", "entwurf", "müller", "план", "budget",
                   "tower", "fileserver", "example.com", "janes-box", "abc123")
        for line in (r"C:\users\jane\Documents\Secret Client\villa plan.3dm", "/home/jane/Desktop/x/villa.log",
                     "/home/jane/Projects/Secret Client/notes.txt", r"open C:\users\jane\Documents\Secret Client",
                     r'L"C:\\users\\jane\\Documents\\Secret Client\\villa.3dm"', r"Z:\mnt\data\Clients\ACME Corp\tower.3dm",
                     r"\\fileserver01\projects\Smith Residence\plan.3dm", r'L"\\\\fileserver01\\projects\\Smith"',
                     r"D:\Work\Smith Residence\textures\wood.png", "/run/media/jane/USB STICK/Müller GmbH/Entwurf 3.3dm",
                     "path=/home/jane/Dokumente/Geheim/план.txt", r"'D:\Jobs\O'Brien tower.3dm'", r"C:\Users\Jane Doe\source\x",
                     "Licensed to Jane Doe", "https://accounts.rhino3d.com/oauth2/token?code=abc123SECRET", "~/Secret Client/x",
                     "file:///home/jane/Secret%20Client/villa.html", "jane.doe@example.com JANE on janes-box",
                     "Importing Smith Residence.gltf", "villa Smith.3dm_backup", "/usr/lib/wine: opening 'Smith tower.dwg'",
                     r"[C:\Program Files\Rhino 9\System\RhinoCore.dll] cannot open Smith tower.dwg", "Jobs/dev/Smith tower.3dm",
                     r"C:\windows\Temp\Secret Client\villa.tmp", r"Z:\Program Files\Smith Residence\a.dll", "/dev/disk/by-label/CLIENT-ACME",
                     "/etc/NetworkManager/system-connections/ACME-WiFi.nmconnection", "/usr/lib/../../home/x/Secret/a.so",
                     r"\Device\HarddiskVolume2\Users\jane\Secret Client\x", r"\??\unix\home\jane\Secret Client", r"Documents\Secret Client\villa.3dm",
                     r"%USERPROFILE%\Secret Client", "$HOME/Secret Client", "-I/home/jane/Secret Client", r"path:\\fileserver01\Smith",
                     "smb://fileserver01/Smith Residence/x", "http://zoo.acme-corp.local:80/x", "Authorization: Bearer abc123", "access_token=abc123",
                     'L"villa Smith - Rhinoceros 9"', "jane_doe2 Jane-Marie DoeJane",
                     r"   at Acme2.X.Y() in D:\Work\Smith Residence\X.cs:line 5".replace("Acme2", "Tool"),
                     "Could not open villa Smith.3dm", "villa Smith.3dm - Rhino 9", r"D:/Work/Smith Residence/a",
                     r'C:\Program Files\Rhino 9\System\Rhino.exe "D:\Secret\villa.3dm"',
                     r'C:\Program Files\Rhino 9\System\Rhino.exe "villa Smith.3dm"', r"\\?\D:\Secret\villa"):
            out = cr.redact(line, user="jane", host="janes-box", full_name="Jane Doe")
            for word in private:
                self.assertNotIn(word, out.lower(), "%s -> %s" % (line, out))

    def test_useful_text_stays(self):
        for line in (r"at Eto.X.Y() in D:\BuildAgent\work\dujour\WebView2Handler.cs:line 592", "=>0 0x006 in nvoglv64 (+0x1234567)",
                     r"C:\Program Files\Rhino 9\System\RhinoCore.dll", "/usr/lib/libGLX_nvidia.so.0", "n/a and read/write",
                     "Exception from HRESULT: 0x88980406", "- Desktop: GNOME, wayland", "   at Python.Runtime.Py.Import(String name)",
                     "   at Rhino.AI.UI.AIPanel.Svg.Show()", "Rhino.exe /nosplash", "See RhinoDotNetCrash.txt on the desktop",
                     "pack://application:,,,/RhinoWindows;component/x.xaml", "   at A.B() in /_/src/libraries/X.cs:line 5",
                     "   at A.B() in C:/BuildAgent/work/X.cs:line 5", "0128:err:module:import_dll Library x.dll not found",
                     "wine: Unhandled page fault on read access to 0000000000000000 at address 00006FFFF1234567 (thread 0128), starting debugger..."):
            self.assertEqual(cr.redact(line, user="jane", host="janes-box", full_name="Jane Doe"), line)
        self.assertIn(":line 5", cr.redact(r"   at A.B() in D:\a\Eto\X.cs:line 5", user="jane", host="b", full_name=""))
        self.assertEqual(cr.redact("https://accounts.rhino3d.com/x?y", user="jane", host="b", full_name=""), "https://accounts.rhino3d.com")

    def test_issue_address(self):
        r = self.run_with(WEBVIEW + "   at Some.Frame()\n" * 2000)
        url = cr.issue_url(r, {"Rhino": "9.3", "App": "1.5.46"})
        self.assertLessEqual(len(url), cr.URL_MAX)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertEqual(q["title"], ["Crash: Rhino 9.3, web panels (WebView2), ArgumentException"])
        self.assertIn("different CoreWebView2Environment", q["body"][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
