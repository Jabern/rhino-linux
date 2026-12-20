#!/usr/bin/env python3
"""Precompiles Rhino 8 or 9's .NET assemblies (ReadyToRun) with Microsoft's crossgen2, so
.NET doesn't compile each method the first time it runs. McNeel ships them as plain IL.

  rhino-precompile.py --prefix PREFIX --version 9 --crossgen2 DIR/crossgen2 [--jobs N]
  rhino-precompile.py --prefix PREFIX --version 9 --undo
  rhino-precompile.py --prefix PREFIX --version 9 --status

Each original is kept under Rhino's folder in .rhino-linux-il/ and put back by --undo.
A precompiled assembly carries its IL too: if the .NET runtime it was compiled for
changes, .NET ignores the native code and compiles as before. After a Rhino update
(new files), run it again: it only compiles files that changed.
"""
import argparse, concurrent.futures, hashlib, json, os, shutil, struct, subprocess, sys, tempfile
from pathlib import Path

RHINO_DIRS = {"8": "Rhino 8", "9": "Rhino 9"}
SKIP_PREFIX = ".rhino-linux-"   # our backup and work folders


def kind(path):
    """'IL', 'R2R', 'native' or None (not a PE file)."""
    try:
        b = path.read_bytes()
    except OSError:
        return None
    if b[:2] != b"MZ" or len(b) < 0x40:
        return None
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    if b[pe:pe + 4] != b"PE\0\0":
        return None
    nsec, optsz = struct.unpack_from("<H", b, pe + 6)[0], struct.unpack_from("<H", b, pe + 20)[0]
    opt = pe + 24
    dd = opt + (96 if struct.unpack_from("<H", b, opt)[0] == 0x10B else 112)
    cli_rva = struct.unpack_from("<I", b, dd + 14 * 8)[0]
    if not cli_rva:
        return "native"
    secs = [struct.unpack_from("<8sIIII", b, opt + optsz + i * 40) for i in range(nsec)]

    def off(rva):
        for _, vs, va, rs, ro in secs:
            if va <= rva < va + max(vs, rs):
                return rva - va + ro
        return None
    o = off(cli_rva)
    if o is None:
        return None
    flags = struct.unpack_from("<I", b, o + 16)[0]
    mnh = struct.unpack_from("<I", b, o + 64)[0]
    if mnh and off(mnh) is not None and b[off(mnh):off(mnh) + 4] == b"RTR\0":
        return "R2R"
    if flags & 0x2 and not flags & 0x20000:  # 32-bit only, not "prefers 32-bit"? leave it
        return "x86"
    return "IL"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--version", required=True, choices=sorted(RHINO_DIRS))
    ap.add_argument("--crossgen2")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--undo", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()

    pf = Path(a.prefix).resolve() / "drive_c" / "Program Files"
    rhino = pf / RHINO_DIRS[a.version]
    if not (rhino / "System" / "Rhino.exe").exists():
        sys.exit("no %s in %s" % (RHINO_DIRS[a.version], a.prefix))
    backup = rhino / ".rhino-linux-il"
    state_file = backup / "state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {"files": {}}

    if a.undo:
        n = 0
        for rel in list(state["files"]):
            src = backup / rel
            if src.exists():
                shutil.copy2(src, rhino / rel)
                n += 1
        shutil.rmtree(backup, ignore_errors=True)
        print("put back %d original assemblies" % n)
        return 0

    runtimes = sorted((pf / "dotnet/shared/Microsoft.NETCore.App").glob("*"))
    if not runtimes:
        sys.exit("no .NET runtime in the prefix")
    netcore = runtimes[-1]
    desktop = pf / "dotnet/shared/Microsoft.WindowsDesktop.App" / netcore.name

    # Rhino loads System/netcore/X.dll before System/X.dll (its .NET Framework copy)
    files = []
    for root, dirs, names in os.walk(rhino):
        dirs[:] = [d for d in dirs if not d.startswith(SKIP_PREFIX)]
        for n in names:
            if n.lower().endswith((".dll", ".rhp", ".exe", ".gha")):
                p = Path(root) / n
                if p.parent == rhino / "System" and (rhino / "System/netcore" / n).exists():
                    continue
                files.append(p)
    done = {rel for rel, v in state["files"].items() if (rhino / rel).exists() and sha(rhino / rel) == v["r2r"]}
    todo = [p for p in files if str(p.relative_to(rhino)) not in done and kind(p) == "IL"]
    if a.status:
        print("%s, .NET %s: %d precompiled, %d not yet" % (RHINO_DIRS[a.version], netcore.name, len(done), len(todo)))
        return 0
    if not a.crossgen2:
        sys.exit("--crossgen2 is needed")

    # references: the framework, then each assembly name once (netcore copies first)
    # work folders beside Rhino, on disk: the compiled copies of Rhino 8 are about 500 MB
    work = Path(tempfile.mkdtemp(prefix=".rhino-linux-r2r-", dir=rhino))
    refdir = work / "refs"
    refdir.mkdir()
    seen = set()
    for d in [netcore, desktop, rhino / "System/netcore", rhino / "System"] + \
            sorted({p.parent for p in files}, key=str):
        for p in sorted(Path(d).glob("*.dll")):
            if p.name.lower() not in seen and kind(p) in ("IL", "R2R"):
                seen.add(p.name.lower())
                os.symlink(p, refdir / p.name)
    outdir = work / "out"
    outdir.mkdir()

    def compile_one(p):
        rel = str(p.relative_to(rhino))
        # crossgen2 only takes .dll and .exe: plug-ins (.rhp, .gha) go in under a .dll name
        name = rel.replace("/", "__")
        src = p
        if p.suffix.lower() not in (".dll", ".exe"):
            src = outdir / (name + ".in.dll")
            shutil.copyfile(p, src)
        out = outdir / (name + ".dll")
        try:  # crossgen2 now and then deadlocks on an assembly
            r = subprocess.run([a.crossgen2, str(src), "-o", str(out), "--targetos", "windows", "--targetarch", "x64",
                                "-O", "-r", str(refdir / "*.dll")], capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return rel, None, ["crossgen2 took over 5 minutes"]
        if r.returncode or not out.exists():
            lines = [l for l in (r.stderr + r.stdout).splitlines() if l.strip() and not l.startswith("   at ")]
            return rel, None, lines[:1] or ["failed"]
        return rel, out, None

    ok = failed = 0
    backup.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for rel, out, err in ex.map(compile_one, todo):
            if err:
                failed += 1
                print("  skipped %s: %s" % (rel, err[0][:150]))
                continue
            dst, keep = rhino / rel, backup / rel
            keep.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, keep)
            st = dst.stat()
            shutil.copyfile(out, dst)
            os.utime(dst, (st.st_atime, st.st_mtime))
            state["files"][rel] = {"il": sha(keep), "r2r": sha(dst)}
            state["runtime"] = netcore.name
            state_file.write_text(json.dumps(state, indent=1))  # --undo knows each file, even if stopped
            ok += 1
    state["runtime"] = netcore.name
    state_file.write_text(json.dumps(state, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    print("%s, .NET %s: precompiled %d assemblies, %d skipped, %d already done"
          % (RHINO_DIRS[a.version], netcore.name, ok, failed, len(done)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
