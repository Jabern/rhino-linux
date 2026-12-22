#!/usr/bin/env python3
"""Rhino performance check: starts Rhino on a hidden screen, runs rhino_perf.py in it
(start time, first use of commands, first drawing of each display mode), and times
how long Rhino takes to close.

  tests/perf/run_perf.py --version 9 --prefix PREFIX [--wine WINE] [--out DIR]
                         [--dxvk-conf FILE] [--cold] [--label NAME]

--cold gives DXVK and the NVIDIA driver empty shader caches (kept under --out, so a
second run with the same --out and no --cold reuses them). Use a test copy of a prefix.
"""
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "webview2"))
import run as wv  # the hidden screen and startup-command helpers

SCRIPT = r"C:\users\Public\perftest\rhino_perf.py"


def rhinos_in(prefix):
    """Rhino.exe processes whose WINEPREFIX is this prefix (other Rhinos on the machine don't count)."""
    pids = subprocess.run(["pgrep", "-x", "Rhino.exe"], capture_output=True, text=True).stdout.split()
    found = []
    for pid in pids:
        try:
            env = Path("/proc", pid, "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        if ("WINEPREFIX=" + str(prefix)).encode() in env:
            found.append(pid)
    return found


def rhino_running(rhino, prefix):
    # The launcher execs Wine, so Rhino.exe is this child process itself. Until it is
    # reaped it stays a zombie that pgrep still finds, so poll it first.
    rhino.poll()
    return bool(rhinos_in(prefix))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="9", choices=["8", "9"])
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--wine")
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--dxvk-conf")
    ap.add_argument("--cold", action="store_true")
    ap.add_argument("--label", default="run")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--close-wait", type=int, default=120, help="seconds to wait for Rhino to close")
    a = ap.parse_args()

    if subprocess.run(["pgrep", "-x", "Rhino.exe"], capture_output=True).returncode == 0:
        sys.exit("a Rhino is already running; close it first")
    prefix = Path(a.prefix).resolve()
    base = Path(a.out).resolve()
    out = base / a.label
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    caches = base / "caches"
    if a.cold:
        shutil.rmtree(caches, ignore_errors=True)
    (caches / "xdg").mkdir(parents=True, exist_ok=True)
    (caches / "nvidia").mkdir(parents=True, exist_ok=True)
    tdir = prefix / "drive_c/users/Public/perftest"
    shutil.rmtree(tdir, ignore_errors=True)
    tdir.mkdir(parents=True)
    shutil.copy(HERE / "rhino_perf.py", tdir)
    run_cmd = ("_-RunPythonScript " if a.version == "8" else "_-ScriptEditor _Run ") + SCRIPT
    settings_file, settings_text = wv.add_startup_command(prefix, a.version, run_cmd)

    screen, senv = wv.start_screen(out)
    env = {k: v for k, v in os.environ.items() if k != "WAYLAND_DISPLAY"}
    env.update(senv)
    env.update({"RHINO_CRASH_WINDOW": "0", "RHINO_PREFIX": str(prefix), "RHINO_VERSION": a.version,
                "XDG_CACHE_HOME": str(caches / "xdg"), "__GL_SHADER_DISK_CACHE_PATH": str(caches / "nvidia")})
    if a.dxvk_conf:
        env["RHINO_DXVK_CONF"] = str(Path(a.dxvk_conf).resolve())
    wine = a.wine or wv.config_wine()
    if a.wine:
        env["WINE"] = a.wine
    ws = Path(wine).with_name("wineserver")
    env["RHINO_WINESERVER"] = str(ws if ws.exists() else Path(wine).parent / "server/wineserver")

    summary = {"label": a.label, "cold": a.cold, "dxvk_conf": a.dxvk_conf}
    t0 = time.time()
    rhino = subprocess.Popen([str(wv.LAUNCHER), "--version", a.version, "/nosplash"], env=env,
                             stdout=open(out / "rhino.log", "wb"), stderr=subprocess.STDOUT)
    result = tdir / "perf.json"
    try:
        while time.time() - t0 < a.timeout:
            lic = subprocess.run(["xdotool", "search", "--name", "^Licensing$"], env=env,
                                 capture_output=True, text=True).stdout.split()
            if lic:
                subprocess.run(["xdotool", "windowactivate", "--sync", lic[0], "key", "Return"],
                               env=env, capture_output=True)
                time.sleep(3)
            if result.exists():
                break
            if rhino.poll() is not None and not rhinos_in(prefix):
                summary["error"] = "Rhino exited before the script finished"
                break
            time.sleep(0.5)
        else:
            summary["error"] = "timed out"
            wv.screenshot(env, out / "timeout.png")
        if result.exists():
            r = json.loads(result.read_text())
            summary.update(r)
            # closing: from RhinoApp.Exit to the last Rhino.exe gone
            t_end = time.time() + a.close_wait
            while time.time() < t_end and rhino_running(rhino, prefix):
                time.sleep(0.2)
            summary["close_s"] = round(time.time() - r["exit_at"], 1)
            if rhino_running(rhino, prefix):
                summary["close_s"] = "over %d" % a.close_wait
                wv.screenshot(env, out / "close-hang.png")
    finally:
        settings_file.write_bytes(settings_text)
        subprocess.run([env["RHINO_WINESERVER"], "-k"], env=dict(env, WINEPREFIX=str(prefix)), capture_output=True)
        try:
            rhino.wait(30)
        except subprocess.TimeoutExpired:
            rhino.kill()
        wv.stop(screen)

    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print("%s: start %.1f s, close %s s%s" % (a.label, summary.get("start_s", -1), summary.get("close_s", "?"),
                                              ", " + summary["error"] if "error" in summary else ""))
    for c in summary.get("commands", []):
        print("  cmd  %-40s %6d ms" % (c["command"], c["first_ms"]))
    for m in summary.get("modes", []):
        print("  mode %-40s %6d ms first, %5d ms again" % (m["mode"], m["first_ms"], m["second_ms"]))
    return 1 if "error" in summary else 0


if __name__ == "__main__":
    sys.exit(main())
