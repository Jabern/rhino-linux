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

    def run_with(self, crash=None, log=None):
        if crash: (self.desk / "RhinoDotNetCrash.txt").write_text(crash)
        if log: self.log.write_text(log)
        return cr.analyse(self.p, self.log, self.since)

    def test_parts(self):
        r = self.run_with(WEBVIEW); self.assertEqual((r["part"], r["sure"]), ("webview", True))
        r = self.run_with(WPF); self.assertEqual((r["part"], r["sure"]), ("wpf", True))
        r = self.run_with(PLUGIN); self.assertEqual((r["part"], r["plugin"]), ("plugin", "AcmeTools"))

    def test_wine_fault_is_a_guess(self):
        r = self.run_with(log=FAULT_GL); self.assertEqual((r["part"], r["sure"]), ("graphics", False))

    def test_module_list_is_not_evidence(self):
        r = self.run_with(log="wine: Unhandled page fault\n=>0 0x1 in rhinocore (+0x1)\nModules:\nPE d3d11\nPE webview2loader\n")
        self.assertEqual((r["crashed"], r["part"]), (True, "unknown"))

    def test_normal_exit_and_old_crash_file(self):
        self.assertFalse(self.run_with()["crashed"])
        f = self.desk / "RhinoDotNetCrash.txt"; f.write_text(WEBVIEW); os.utime(f, (1, 1))
        self.assertFalse(self.run_with()["crashed"])

    def test_nothing_private(self):
        text = cr.redact(r"C:\users\jane\Documents\Secret Client\villa plan.3dm /home/jane/Desktop/x/y.log "
                         "jane.doe@example.com JANE on janes-box", user="jane", host="janes-box")
        for private in ("jane", "Secret", "villa", "example.com"):
            self.assertNotIn(private, text.lower() if private == "jane" else text)

    def test_issue_address(self):
        r = self.run_with(WEBVIEW + "   at Some.Frame()\n" * 2000)
        url = cr.issue_url(r, {"Rhino": "9.3", "App": "1.5.46"})
        self.assertLessEqual(len(url), cr.URL_MAX)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertEqual(q["title"], ["Crash: Rhino 9.3, web panels (WebView2), ArgumentException"])
        self.assertIn("different CoreWebView2Environment", q["body"][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
