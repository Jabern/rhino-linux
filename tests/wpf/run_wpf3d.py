#!/usr/bin/env python3
"""WPF 3D window test (issue #16): runs wpf3d_test.py inside Rhino on a hidden screen
and checks that its Viewport3D window shows the red box after it opens, is maximized,
restored, minimized and restored, and resized, rather than a white or black window.

  tests/wpf/run_wpf3d.py --version 9 --prefix PREFIX [--wine WINE] [--d3d9 native|builtin]
                         [--wpf hardware|software] [--out DIR]

Use a test copy of a prefix; Rhino is stopped with wineserver -k at the end.
"""
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "webview2"))
import run as wv  # noqa: E402  (hidden screen, startup command, helpers)

STEPS = ["open", "maximized", "restored", "unminimized", "resized"]
SCRIPT = r"C:\users\Public\wpf3dtest\wpf3d_test.py"


def judge(png):
    """Shares of white, black and box-red pixels in the window's picture."""
    im = Image.open(png).convert("RGB")
    w, h = im.size
    im = im.crop((4, 4, max(5, w - 4), max(5, h - 4))).resize((200, 150))
    px = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
    n = len(px)
    white = sum(1 for r, g, b in px if r > 235 and g > 235 and b > 235) / n
    black = sum(1 for r, g, b in px if r < 12 and g < 12 and b < 12) / n
    red = sum(1 for r, g, b in px if r > 90 and r > 2 * g and r > 2 * b) / n
    return {"size": [w, h], "white": round(white, 3), "black": round(black, 3), "red": round(red, 3),
            "ok": red > 0.01 and white < 0.1 and black < 0.1}


def sizes_ok(steps):
    """Each step must really have changed the window: maximized wider than when it
    opened, restored back to that size, resized larger again."""
    try:
        o, m, r, u, z = (steps[k]["size"] for k in STEPS)
    except KeyError:
        return False
    return m[0] > o[0] + 100 and abs(r[0] - o[0]) < 20 and abs(u[0] - o[0]) < 20 and z[0] > o[0] + 100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, choices=["7", "8", "9"])
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--wine")
    ap.add_argument("--d3d9", choices=["native", "builtin"], default="native")
    ap.add_argument("--wpf", choices=["hardware", "software"], default="hardware")
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--content", choices=["3d", "2d"], default="3d",
                    help="2d: a plain WPF rectangle instead of the Viewport3D")
    a = ap.parse_args()

    if subprocess.run(["pgrep", "-x", "Rhino.exe"], capture_output=True).returncode == 0:
        sys.exit("a Rhino is already running; close it first (never two Rhinos at once)")
    wine = a.wine or wv.config_wine()
    if not wine:
        sys.exit("no Wine found: pass --wine")
    ws = Path(wine).with_name("wineserver")
    wineserver = str(ws if ws.exists() else Path(wine).parent / "server/wineserver")
    prefix = Path(a.prefix).resolve()
    tag = "rhino%s-d3d9_%s-%s%s" % (a.version, a.d3d9, a.wpf, "-2d" if a.content == "2d" else "")
    out = Path(a.out).resolve() / tag
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    tdir = prefix / "drive_c/users/Public/wpf3dtest"
    shutil.rmtree(tdir, ignore_errors=True)
    tdir.mkdir(parents=True)
    shutil.copy(HERE / "wpf3d_test.py", tdir)
    if a.content == "2d":
        (tdir / "content-2d").touch()
    run_cmd = ("_-RunPythonScript " if a.version in ("7", "8") else "_-ScriptEditor _Run ") + SCRIPT
    crash = list(prefix.glob("drive_c/users/*/Desktop/RhinoDotNetCrash.txt"))
    crash_before = {str(c): c.stat().st_mtime for c in crash}

    summary = {"version": a.version, "d3d9": a.d3d9, "wpf": a.wpf, "steps": {}}
    xshot = [sys.executable, str(HERE.parent / "webview2" / "xshot.py")]
    screen = rhino = None
    settings_file, settings_text = wv.add_startup_command(prefix, a.version, run_cmd)
    try:
        screen, senv = wv.start_screen(out)
        env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY",)}
        env.update(senv)
        env.update({"RHINO_CRASH_WINDOW": "0", "RHINO_PREFIX": str(prefix), "RHINO_VERSION": a.version, "RHINO_WPF": a.wpf,
                    "RHINO_WINESERVER": wineserver,
                    "WINEDLLOVERRIDES": "d3d9=" + ("b" if a.d3d9 == "builtin" else "n")})
        if a.wine:
            env["WINE"] = a.wine
        t0 = time.time()
        rhino = subprocess.Popen([str(wv.LAUNCHER), "--version", a.version, "/nosplash"],
                                 env=env, stdout=open(out / "rhino.log", "wb"), stderr=subprocess.STDOUT)
        if subprocess.run(xshot + ["wait", "Rhino " + a.version, "300"], env=env,
                          capture_output=True).returncode:
            summary["error"] = "Rhino's main window did not appear"
        pending = list(STEPS)
        while "error" not in summary and time.time() - t0 < a.timeout:
            if (tdir / "all.done").exists():
                break
            if rhino.poll() is not None and subprocess.run(["pgrep", "-x", "Rhino.exe"],
                                                            capture_output=True).returncode:
                summary["error"] = "Rhino exited"
                break
            lic = subprocess.run(["xdotool", "search", "--name", "^Licensing$"], env=env,
                                 capture_output=True, text=True).stdout.split()
            if lic:
                subprocess.run(["xdotool", "windowactivate", "--sync", lic[0], "key", "Return"],
                               env=env, capture_output=True)
                time.sleep(3)
            for st in list(pending):
                if (tdir / ("step-%s.ready" % st)).exists():
                    wid = subprocess.run(xshot + ["wait", "WPF3D test window", "10"], env=env,
                                         capture_output=True, text=True).stdout.split()
                    png = out / ("%s.png" % st)
                    if wid:
                        subprocess.run(xshot + ["win", wid[0], str(png)], env=env, capture_output=True)
                    wv.screenshot(env, out / ("%s-screen.png" % st))
                    summary["steps"][st] = judge(png) if png.exists() else {"ok": False, "error": "no window"}
                    (tdir / ("step-%s.done" % st)).touch()
                    pending.remove(st)
            time.sleep(1)
        else:
            if "error" not in summary:
                summary["error"] = "timed out"
        if "error" in summary:
            wv.screenshot(env, out / "error.png")
    finally:
        settings_file.write_bytes(settings_text)
        subprocess.run([wineserver, "-k"], env=dict(os.environ, WINEPREFIX=str(prefix)), capture_output=True)
        if rhino is not None:
            try:
                rhino.wait(30)
            except subprocess.TimeoutExpired:
                rhino.kill()
        if screen is not None:
            wv.stop(screen)

    res = tdir / "result.json"
    summary["script"] = json.loads(res.read_text()) if res.exists() else None
    shutil.rmtree(tdir, ignore_errors=True)
    crash = list(prefix.glob("drive_c/users/*/Desktop/RhinoDotNetCrash.txt"))
    summary["crash_log"] = [str(c) for c in crash if c.stat().st_mtime != crash_before.get(str(c))]
    summary["sizes_ok"] = sizes_ok(summary["steps"])
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    ok = (len(summary["steps"]) == len(STEPS) and all(s["ok"] for s in summary["steps"].values())
          and summary["sizes_ok"] and not summary["crash_log"] and "error" not in summary
          and (summary["script"] or {}).get("ok"))
    print(tag, "WPF tier", (summary["script"] or {}).get("tier"))
    for st, s in summary["steps"].items():
        print("  %-12s %s" % (st, s))
    print("  window sizes changed as asked:", summary["sizes_ok"])
    if "error" in summary:
        print("  error:", summary["error"])
    if summary["script"] and summary["script"].get("error"):
        print("  script error:", summary["script"]["error"].strip().splitlines()[-1])
    print("  crash log written:", summary["crash_log"] or "no")
    print("RESULT", "PASS" if ok else "FAIL", "-", out)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
