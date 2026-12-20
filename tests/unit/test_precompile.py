#!/usr/bin/env python3
"""tools/rhino-precompile.py with a stand-in crossgen2 and tiny made-up PE files:
precompile, status, undo, a stop in the middle, a Rhino update in between, a
"Rhino 9 WIP" folder and two .NET runtimes. Needs no Wine, Rhino or network.

    python3 tests/unit/test_precompile.py
"""
import os, shutil, struct, subprocess, sys, tempfile, unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "tools" / "rhino-precompile.py"


def pe(payload, r2r=False):
    """A minimal PE32+ file with a CLI header; r2r adds a ReadyToRun header."""
    sec_va, sec_raw = 0x1000, 0x200
    body = bytearray(0x200)
    cli = 0
    struct.pack_into("<I", body, cli, 72)                    # cb
    struct.pack_into("<I", body, cli + 16, 1)                # flags: IL only
    if r2r:
        struct.pack_into("<II", body, cli + 64, sec_va + 0x100, 16)   # ManagedNativeHeader
        body[0x100:0x104] = b"RTR\0"
    body[0x180:0x180 + len(payload[:120])] = payload[:120]
    opt = bytearray(240)
    struct.pack_into("<H", opt, 0, 0x20B)
    struct.pack_into("<II", opt, 112 + 14 * 8, sec_va, 72)   # CLI data directory
    sect = struct.pack("<8sIIII", b".text\0\0\0", 0x200, sec_va, 0x200, sec_raw) + b"\0" * 16
    hdr = bytearray(0x40)
    hdr[0:2] = b"MZ"
    struct.pack_into("<I", hdr, 0x3C, 0x40)
    coff = b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, len(opt), 0x22)
    head = bytes(hdr) + coff + bytes(opt) + sect
    return head + b"\0" * (sec_raw - len(head)) + bytes(body)


FAKE_CROSSGEN2 = r'''#!/usr/bin/env python3
import sys
sys.path.insert(0, %r)
from test_precompile import pe
src, out = sys.argv[1], sys.argv[sys.argv.index("-o") + 1]
data = open(src, "rb").read()
if b"FAIL" in data:
    sys.exit("Error: cannot compile")
open(out, "wb").write(pe(b"r2r:" + data[-60:], r2r=True))
''' % str(Path(__file__).resolve().parent)


class Precompile(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.prefix = self.tmp / "prefix"
        self.pf = self.prefix / "drive_c" / "Program Files"
        for v in ("9.0.1", "10.0.2"):
            (self.pf / "dotnet/shared/Microsoft.NETCore.App" / v).mkdir(parents=True)
            (self.pf / "dotnet/shared/Microsoft.NETCore.App" / v / "System.Runtime.dll").write_bytes(pe(b"rt" + v.encode()))
        self.cg = self.tmp / "crossgen2"
        self.cg.write_text(FAKE_CROSSGEN2)
        self.cg.chmod(0o755)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def rhino(self, name="Rhino 9"):
        r = self.pf / name
        (r / "System/netcore").mkdir(parents=True)
        (r / "Plug-ins").mkdir()
        (r / "System/Rhino.exe").write_bytes(b"MZ native")
        self.files = {"System/RhinoCommon.dll": pe(b"IL RhinoCommon"),
                      "System/netcore/Eto.dll": pe(b"IL Eto"),
                      "Plug-ins/Tool.rhp": pe(b"IL Tool plug-in"),
                      "Plug-ins/Broken.dll": pe(b"IL FAIL")}
        for rel, data in self.files.items():
            (r / rel).write_bytes(data)
        return r

    def run_tool(self, *args, ok=True):
        p = subprocess.run([sys.executable, str(TOOL), "--prefix", str(self.prefix), "--version", "9",
                            "--crossgen2", str(self.cg), "--jobs", "2", *args], capture_output=True, text=True)
        if ok:
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout + p.stderr

    def test_precompile_and_undo(self):
        r = self.rhino()
        out = self.run_tool()
        self.assertIn("precompiled 3 assemblies, 1 skipped", out)
        self.assertIn(".NET 10.0.2", out)                     # newest runtime, by version
        for rel in ("System/RhinoCommon.dll", "System/netcore/Eto.dll", "Plug-ins/Tool.rhp"):
            self.assertIn(b"RTR\0", (r / rel).read_bytes())
        self.assertEqual((r / "Plug-ins/Broken.dll").read_bytes(), self.files["Plug-ins/Broken.dll"])
        self.assertIn("3 precompiled, 1 not yet", self.run_tool("--status"))
        self.assertIn("already done", self.run_tool())        # nothing to do twice
        self.assertIn("put back 3 original", self.run_tool("--undo"))
        for rel, data in self.files.items():
            self.assertEqual((r / rel).read_bytes(), data, rel)
        self.assertFalse((r / ".rhino-linux-il").exists())
        self.assertFalse(list(r.glob(".rhino-linux-r2r-*")))

    def test_stop_in_the_middle(self):
        r = self.rhino()
        self.run_tool()
        # a stop that truncated a file and lost the state file
        (r / "System/RhinoCommon.dll").write_bytes(b"MZ\0\0half")
        (r / ".rhino-linux-il/state.json").write_text('{"files": {"System/Rhi')
        (r / "System/netcore/Eto.dll.rhino-linux-new").write_bytes(b"partial")
        (r / ".rhino-linux-r2r-x").mkdir()
        self.assertIn("put back 3 original", self.run_tool("--undo"))
        for rel, data in self.files.items():
            self.assertEqual((r / rel).read_bytes(), data, rel)
        self.assertFalse((r / "System/netcore/Eto.dll.rhino-linux-new").exists())
        self.assertFalse((r / ".rhino-linux-r2r-x").exists())

    def test_undo_restores_files_cut_short(self):
        # a precompiled file cut off after a valid header (longer than 0x40 bytes)
        r = self.rhino()
        self.run_tool()
        whole = (r / "System/RhinoCommon.dll").read_bytes()
        for n in (0x48, 0x90, 0x110, 0x190):
            (r / "System/RhinoCommon.dll").write_bytes(whole[:n])
            out = self.run_tool("--undo")
            self.assertIn("put back", out)
            for rel, data in self.files.items():
                self.assertEqual((r / rel).read_bytes(), data, rel)
            self.run_tool()

    def test_undo_after_rhino_update(self):
        r = self.rhino()
        self.run_tool()
        new = pe(b"IL RhinoCommon, newer Rhino")
        (r / "System/RhinoCommon.dll").write_bytes(new)
        out = self.run_tool("--undo")
        self.assertIn("put back 2 original", out)
        self.assertIn("kept 1", out)
        self.assertEqual((r / "System/RhinoCommon.dll").read_bytes(), new)

    def test_undo_after_rhino_removed_files(self):
        r = self.rhino()
        self.run_tool()
        (r / "System/RhinoCommon.dll").unlink()          # dropped by a Rhino update
        shutil.rmtree(r / "Plug-ins")                     # a whole folder gone
        out = self.run_tool("--undo")
        self.assertIn("put back 1 original", out)
        self.assertIn("kept 2", out)
        self.assertFalse((r / "System/RhinoCommon.dll").exists())
        self.assertFalse((r / "Plug-ins").exists())
        self.assertIn("put back 0", self.run_tool("--undo"))  # nothing left over

    def test_wip_folder_and_runtime(self):
        r = self.rhino("Rhino 9 WIP")
        out = self.run_tool("--runtime", "9.0.1")
        self.assertIn("Rhino 9 WIP, .NET 9.0.1: precompiled 3", out)
        self.assertIn("no .NET runtime 8.0.0", self.run_tool("--runtime", "8.0.0", ok=False))
        self.assertIn("put back 3", self.run_tool("--undo"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
