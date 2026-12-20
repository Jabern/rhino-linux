#!/usr/bin/env python3
"""Precompiles Rhino 8 or 9's .NET assemblies (ReadyToRun) with Microsoft's crossgen2, so
.NET doesn't compile each method the first time it runs. McNeel ships them as plain IL.

  rhino-precompile.py --prefix PREFIX --version 9 --crossgen2 DIR/crossgen2 [--jobs N]
  rhino-precompile.py --prefix PREFIX --version 9 --undo
  rhino-precompile.py --prefix PREFIX --version 9 --status
  (--rhino-dir "Rhino 9 WIP": Rhino's folder name, when it isn't "Rhino N";
   --runtime 10.0.2: the .NET runtime, when not the newest in the prefix)

Each original is kept under Rhino's folder in .rhino-linux-il/ and put back by --undo.
A file is only ever replaced by renaming a complete copy over it, and the state file
records it first, so a stop at any moment leaves either the original or the
precompiled assembly, and --undo knows about it. --undo puts back only assemblies
that are still the precompiled ones: a file a Rhino update replaced stays.
A precompiled assembly carries its IL too: if the .NET runtime it was compiled for
changes, .NET ignores the native code and compiles as before. After a Rhino update
(new files), run it again: it only compiles files that changed.
"""
import argparse, concurrent.futures, hashlib, json, os, shutil, struct, subprocess, sys, tempfile
from pathlib import Path

RHINO_DIRS = {"8": "Rhino 8", "9": "Rhino 9"}
SKIP_PREFIX = ".rhino-linux-"   # our backup and work folders


def kind(path):
    """'IL', 'R2R', 'native' or None (not a PE file, or one cut short)."""
    try:
        b = path.read_bytes()
    except OSError:
        return None
    try:
        return _kind(b)
    except (struct.error, IndexError):
        return None


def _kind(b):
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
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def replace_with(src, dst, mtime_from=None):
    """Copy src over dst by renaming a complete copy into place."""
    tmp = dst.with_name(dst.name + ".rhino-linux-new")
    st = (mtime_from or dst).stat() if (mtime_from or dst).exists() else None
    shutil.copyfile(src, tmp)
    if st:
        os.utime(tmp, (st.st_atime, st.st_mtime))
    os.replace(tmp, dst)


def version_key(path):
    return [int(x) if x.isdigit() else x for x in path.name.replace("-", ".").split(".")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--version", required=True, choices=sorted(RHINO_DIRS))
    ap.add_argument("--rhino-dir", help="Rhino's folder in Program Files, e.g. 'Rhino 9 WIP'")
    ap.add_argument("--runtime", help=".NET runtime version to compile for (default: the newest)")
    ap.add_argument("--crossgen2")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--undo", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()

    pf = Path(a.prefix).resolve() / "drive_c" / "Program Files"
    names = [a.rhino_dir] if a.rhino_dir else [RHINO_DIRS[a.version], RHINO_DIRS[a.version] + " WIP"]
    rhino = next((pf / n for n in names if (pf / n / "System" / "Rhino.exe").exists()), None)
    if not rhino:
        sys.exit("no %s in %s" % (names[0], a.prefix))
    backup = rhino / ".rhino-linux-il"
    state_file = backup / "state.json"

    def write_state():
        backup.mkdir(exist_ok=True)
        tmp = state_file.with_name("state.json.new")
        tmp.write_text(json.dumps(state, indent=1))
        os.replace(tmp, state_file)

    try:
        state = json.loads(state_file.read_text()) if state_file.exists() else {"files": {}}
    except (OSError, ValueError):
        state = {"files": {}}
    # every kept original counts, also one a stop kept out of the state file
    if backup.is_dir():
        for k in backup.rglob("*"):
            if not k.is_file() or k.name.endswith(".rhino-linux-new"):
                continue
            if not (k.parent == backup and k.name.startswith("state.json")):
                rel = str(k.relative_to(backup))
                state["files"].setdefault(rel, {"il": sha(k), "r2r": None})

    # leftovers of a stopped run
    for p in rhino.glob(".rhino-linux-r2r-*"):
        shutil.rmtree(p, ignore_errors=True)
    for p in rhino.rglob("*.rhino-linux-new"):
        p.unlink(missing_ok=True)

    if a.undo:
        restored = kept = failed = 0
        for rel, v in list(state["files"].items()):
            keep, cur = backup / rel, rhino / rel
            try:
                if keep.exists() and cur.exists():
                    now = sha(cur)
                    ours = now is not None and now == v.get("r2r")
                    broken = kind(cur) is None
                    unknown = v.get("r2r") is None and kind(cur) == "R2R"
                    if ours or broken or unknown:
                        replace_with(keep, cur)
                        restored += 1
                    elif now != v.get("il"):
                        kept += 1   # a Rhino update replaced it: keep the new file
                elif keep.exists():
                    kept += 1       # a Rhino update removed it (replacing is by rename, never a stop)
                keep.unlink(missing_ok=True)
            except OSError as e:    # this one stays in the state for the next undo; go on
                failed += 1
                print("could not put back %s: %s" % (rel, e), file=sys.stderr)
                continue
            del state["files"][rel]
            write_state()
        if failed:
            print("put back %d original assemblies, %d could not be put back" % (restored, failed))
            return 1
        shutil.rmtree(backup, ignore_errors=True)
        print("put back %d original assemblies%s" % (
            restored, ", kept %d that a Rhino update replaced or removed" % kept if kept else ""))
        return 0

    runtimes = sorted((pf / "dotnet/shared/Microsoft.NETCore.App").glob("*"), key=version_key)
    if a.runtime:
        runtimes = [r for r in runtimes if r.name == a.runtime]
    if not runtimes:
        sys.exit("no .NET runtime %sin the prefix" % (a.runtime + " " if a.runtime else ""))
    netcore = runtimes[-1]
    desktop = pf / "dotnet/shared/Microsoft.WindowsDesktop.App" / netcore.name

    # Rhino loads System/netcore/X.dll before System/X.dll (its .NET Framework copy)
    files = []
    for root, dirs, fnames in os.walk(rhino):
        dirs[:] = [d for d in dirs if not d.startswith(SKIP_PREFIX)]
        for n in fnames:
            if n.lower().endswith((".dll", ".rhp", ".exe", ".gha")):
                p = Path(root) / n
                if p.parent == rhino / "System" and (rhino / "System/netcore" / n).exists():
                    continue
                files.append(p)
    done = {rel for rel, v in state["files"].items() if (rhino / rel).exists() and sha(rhino / rel) == v["r2r"]}
    todo = [p for p in files if str(p.relative_to(rhino)) not in done and kind(p) == "IL"]
    if a.status:
        print("%s, .NET %s: %d precompiled, %d not yet" % (rhino.name, netcore.name, len(done), len(todo)))
        return 0
    if not a.crossgen2:
        sys.exit("--crossgen2 is needed")

    # work folders beside Rhino, on disk: the compiled copies of Rhino 8 are about 500 MB
    work = Path(tempfile.mkdtemp(prefix=".rhino-linux-r2r-", dir=rhino))
    try:
        # references: the framework, then each assembly name once (netcore copies first)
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
                r = subprocess.run([a.crossgen2, str(src), "-o", str(out), "--targetos", "windows",
                                    "--targetarch", "x64", "-O", "-r", str(refdir / "*.dll")],
                                   capture_output=True, text=True, timeout=300)
            except subprocess.TimeoutExpired:
                return rel, None, ["crossgen2 took over 5 minutes"]
            if r.returncode or not out.exists() or kind(out) != "R2R":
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
                replace_with(dst, keep, mtime_from=dst)            # 1. the original, complete
                state["files"][rel] = {"il": sha(keep), "r2r": sha(out)}
                state["runtime"] = netcore.name
                write_state()                                      # 2. recorded
                replace_with(out, dst)                             # 3. swapped in one rename
                out.unlink()
                ok += 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("%s, .NET %s: precompiled %d assemblies, %d skipped, %d already done"
          % (rhino.name, netcore.name, ok, failed, len(done)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
