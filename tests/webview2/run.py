#!/usr/bin/env python3
"""Rhino WebView2 test suite: runs rhino_wv2_tests.py inside Rhino 8 or 9 with one
WebView2 choice (RHINO_WEBVIEW=native or edge), on a hidden headless GNOME screen so
the desktop is left alone, and screenshots Rhino's own web panels.

  tests/webview2/run.py --version 8 --mode native --prefix PREFIX [--wine WINE] [--out DIR]

PREFIX should be a test copy of a Rhino prefix: Rhino is started in it and stopped
with wineserver -k at the end. Exits 0 when every test passed.
"""
import argparse, json, os, shutil, signal, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAUNCHER = HERE.parent.parent / "tools" / "rhino-linux"
STEPS = ["script-editor", "command-help", "web-browser"]
SCRIPT = r"C:\users\Public\wv2test\rhino_wv2_tests.py"


def config_wine():
    cfg = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "rhino-linux/config"
    for line in cfg.read_text().splitlines() if cfg.exists() else []:
        if line.startswith("RHINO_WINE="):
            return line.split("=", 1)[1].strip('"')
    return shutil.which("wine")


def add_startup_command(prefix, version, command):
    """Rhino's "run these commands every time Rhino starts" (Options/General/
    StartupCommands in its settings file). Returns the settings file and its original text, to put back."""
    files = list(prefix.glob("drive_c/users/*/AppData/Roaming/McNeel/Rhinoceros/%s.0/settings/"
                             "settings-Scheme__Default.xml" % version))
    if not files:
        sys.exit("no Rhino %s settings file in %s: start this Rhino once first" % (version, prefix))
    f = files[0]
    original = f.read_bytes()
    text = original.decode("utf-8-sig")
    nl = "\r\n" if "\r\n" in text else "\n"
    entry = '<entry key="StartupCommands">%s</entry>' % command.replace("&", "&amp;").replace("<", "&lt;")
    if '<child key="General">' in text:
        text = text.replace('<child key="General">', '<child key="General">' + nl + '        ' + entry, 1)
    elif '<child key="Options">' in text:
        text = text.replace('<child key="Options">', '<child key="Options">' + nl + '      <child key="General">'
                            + nl + '        ' + entry + nl + '      </child>', 1)
    else:
        sys.exit("no Options section in " + str(f))
    f.write_bytes((b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b"") + text.encode("utf-8"))
    return f, original


def screenshot(env, png):
    subprocess.run([sys.executable, str(HERE / "xshot.py"), "shot", str(png)], env=env, capture_output=True)


def browser_processes(prefix, wine_dir):
    """The browser processes Rhino started: Edge's msedgewebview2.exe in this prefix
    (by its WINEPREFIX), and WebView2-Linux's wv2host from this Wine (by its program
    file: Chromium rewrites the command line and environment of its processes)."""
    counts = {"wv2host": 0, "msedgewebview2": 0}
    host = os.path.realpath(os.path.join(wine_dir, "lib", "wine-webview2", "wv2host"))
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if os.path.realpath("/proc/%s/exe" % pid) == host:
                counts["wv2host"] += 1
                continue
            argv0 = open("/proc/%s/cmdline" % pid, "rb").read().split(b"\0")[0].decode(errors="replace")
            if argv0.replace("\\", "/").rsplit("/", 1)[-1].lower() != "msedgewebview2.exe":
                continue
            env = open("/proc/%s/environ" % pid, "rb").read().split(b"\0")
        except OSError:
            continue
        if ("WINEPREFIX=" + str(prefix)).encode() in env:
            counts["msedgewebview2"] += 1
    return counts


def start_screen(out):
    """A headless mutter with Xwayland, as build-wine/test-screen used: returns (proc, env)."""
    envfile = out / "screen.env"
    envfile.unlink(missing_ok=True)
    inner = out / "screen-inner.sh"
    inner.write_text('#!/bin/sh\nxdpyinfo >/dev/null 2>&1\n'
                     '{ echo "DISPLAY=$DISPLAY"; echo "XAUTHORITY=$XAUTHORITY"; } > "$1.tmp" && mv "$1.tmp" "$1"\n'
                     'exec sleep infinity\n')
    inner.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY")}
    log = open(out / "mutter.log", "wb")
    proc = subprocess.Popen(["dbus-run-session", "--", "mutter", "--wayland", "--headless",
                             "--virtual-monitor", "1920x1080", "--wayland-display", "wv2test-wl",
                             "--", str(inner), str(envfile)],
                            env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(60):
        if envfile.exists():
            return proc, dict(l.split("=", 1) for l in envfile.read_text().split())
        time.sleep(0.5)
    stop(proc)
    sys.exit("the hidden screen did not start; see " + str(out / "mutter.log"))


def stop(proc):
    """Stops the hidden screen: dbus-run-session, mutter and everything under them.
    mutter can outlive dbus-run-session, keep the screen's name and lock, and make the
    next run's screen fail to start, so it waits for each process and kills what's left."""
    def descendants(pid):
        kids = []
        for p in filter(str.isdigit, os.listdir("/proc")):
            try:
                ppid = int(open("/proc/%s/stat" % p).read().rsplit(")", 1)[1].split()[1])
            except (OSError, IndexError, ValueError):
                continue
            if ppid == pid:
                kids += [int(p)] + descendants(int(p))
        return kids
    def alive(pid):
        try:
            return open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()[0] != "Z"
        except (OSError, IndexError):
            return False
    pids = [proc.pid] + descendants(proc.pid)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for pid in pids:
            try:
                os.kill(pid, sig)
            except OSError:
                pass
        try:
            proc.wait(5)
        except Exception:
            pass
        end = time.time() + 10
        while time.time() < end and any(alive(p) for p in pids):
            time.sleep(0.2)
        if not any(alive(p) for p in pids):
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, choices=["8", "9"])
    ap.add_argument("--mode", required=True, choices=["native", "edge"])
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--wine", help="wine binary (default: the launcher's own choice)")
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--start-timeout", type=int, default=180,
                    help="seconds for the test script to start after the command is typed")
    a = ap.parse_args()

    if subprocess.run(["pgrep", "-x", "Rhino.exe"], capture_output=True).returncode == 0:
        sys.exit("a Rhino is already running; close it first (never two Rhinos at once)")
    prefix = Path(a.prefix).resolve()
    tag = "rhino%s-%s" % (a.version, a.mode)
    out = Path(a.out).resolve() / tag
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    tdir = prefix / "drive_c/users/Public/wv2test"
    shutil.rmtree(tdir, ignore_errors=True)
    tdir.mkdir(parents=True)
    shutil.copy(HERE / "rhino_wv2_tests.py", tdir)
    # Rhino runs the script as a startup command: Wine quotes a /runscript="..." argument
    # in a way Rhino doesn't parse, and Rhino 9's command autocomplete loses typed keys.
    # Rhino 9 has no RunPythonScript; its script editor runs a file.
    run_cmd = ("_-RunPythonScript " if a.version == "8" else "_-ScriptEditor _Run ") + SCRIPT
    settings_file, settings_text = add_startup_command(prefix, a.version, run_cmd)
    crash = list(prefix.glob("drive_c/users/*/Desktop/RhinoDotNetCrash.txt"))
    crash_before = {str(c): c.stat().st_mtime for c in crash}

    screen, senv = start_screen(out)
    env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY",)}
    env.update(senv)
    env.update({"RHINO_PREFIX": str(prefix), "RHINO_WEBVIEW": a.mode, "RHINO_VERSION": a.version,
                "WV2HOST_LOG": str(out / "wv2host.log")})
    wine = a.wine or config_wine()
    wine_dir = str(Path(wine).resolve().parent.parent)  # bin/wine -> the Wine folder
    if a.wine:
        env["WINE"] = a.wine
    ws = Path(wine).with_name("wineserver")
    env["RHINO_WINESERVER"] = str(ws if ws.exists() else Path(wine).parent / "server/wineserver")
    wineserver = env["RHINO_WINESERVER"]

    summary = {"version": a.version, "mode": a.mode, "steps": {}, "processes": []}
    t0 = time.time()
    rhino = subprocess.Popen([str(LAUNCHER), "--version", a.version, "/nosplash"],
                             env=env, stdout=open(out / "rhino.log", "wb"), stderr=subprocess.STDOUT)
    results = tdir / "results.json"
    try:
        title = "Rhino " + a.version
        if subprocess.run([sys.executable, str(HERE / "xshot.py"), "wait", title, "300"], env=env,
                          capture_output=True).returncode:
            summary["error"] = "Rhino's main window did not appear"
            screenshot(env, out / "no-window.png")
            raise RuntimeError(summary["error"])
        pending = list(STEPS)
        t_sent = time.time()
        while time.time() - t0 < a.timeout:
            if not results.exists() and time.time() - t_sent > a.start_timeout + 60:
                summary["error"] = "the test script did not start within %d s" % a.start_timeout
                screenshot(env, out / "no-start.png")
                break
            if (tdir / "ui.done").exists():
                break
            if rhino.poll() is not None and not subprocess.run(["pgrep", "-x", "Rhino.exe"],
                                                                capture_output=True).returncode == 0:
                summary["error"] = "Rhino exited"
                break
            # "Your license is or was in use on <this computer>. Keep using Rhino here?":
            # Cloud Zoo asks when another prefix used the license last; Yes is the default.
            lic = subprocess.run(["xdotool", "search", "--name", "^Licensing$"], env=env,
                                 capture_output=True, text=True).stdout.split()
            if lic:
                subprocess.run(["xdotool", "windowactivate", "--sync", lic[0], "key", "Return"],
                               env=env, capture_output=True)
                summary["license_prompt"] = "answered Yes"
                time.sleep(3)
            for step in list(pending):
                if (tdir / ("step-%s.ready" % step)).exists():
                    png = out / ("%s.png" % step)
                    screenshot(env, png)
                    summary["steps"][step] = {"screenshot": str(png), "processes": browser_processes(prefix, wine_dir),
                                              "at_s": round(time.time() - t0)}
                    (tdir / ("step-%s.done" % step)).touch()
                    pending.remove(step)
            time.sleep(1)
        else:
            summary["error"] = "timed out after %d s" % a.timeout
            screenshot(env, out / "timeout.png")
        summary["processes"] = browser_processes(prefix, wine_dir)
    except RuntimeError:
        pass
    finally:
        settings_file.write_bytes(settings_text)
        wenv = dict(env, WINEPREFIX=str(prefix))
        subprocess.run([wineserver, "-k"], env=wenv, capture_output=True)
        try:
            rhino.wait(30)
        except subprocess.TimeoutExpired:
            rhino.kill()
        stop(screen)

    if results.exists():
        r = json.loads(results.read_text())
        summary["rhino"], summary["results"], summary["api_done"] = r["rhino"], r["results"], r["done"]
        if (tdir / "capture.png").exists():
            shutil.copy(tdir / "capture.png", out / "capture.png")
    else:
        summary["results"], summary["api_done"] = [], False
    crash = list(prefix.glob("drive_c/users/*/Desktop/RhinoDotNetCrash.txt"))
    summary["crash_log"] = [str(c) for c in crash if c.stat().st_mtime != crash_before.get(str(c))]
    expect = "wv2host" if a.mode == "native" else "msedgewebview2"
    other = "msedgewebview2" if a.mode == "native" else "wv2host"
    used = [s["processes"] for s in summary["steps"].values()]
    summary["browser_ok"] = bool(used) and all(p[expect] > 0 and p[other] == 0 for p in used)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))

    failed = [t for t in summary["results"] if not t["ok"]]
    print("%s (%s): %d tests, %d failed%s" % (tag, summary.get("rhino", "?"), len(summary["results"]), len(failed),
                                             ", " + summary["error"] if "error" in summary else ""))
    for t in summary["results"]:
        print("  %s %-62s %6d ms  %s" % ("PASS" if t["ok"] else "FAIL", t["name"], t["ms"],
                                         str(t["detail"]).splitlines()[0][:90]))
    for step, s in summary["steps"].items():
        print("  UI   %-62s %s" % (step, s["processes"]))
    print("  browser processes as expected (%s only): %s" % (expect, summary["browser_ok"]))
    print("  crash log written: %s" % (summary["crash_log"] or "no"))
    ok = summary["api_done"] and not failed and summary["browser_ok"] and not summary["crash_log"] \
        and len(summary["steps"]) == len(STEPS) and "error" not in summary
    print("RESULT", "PASS" if ok else "FAIL", "-", out)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
