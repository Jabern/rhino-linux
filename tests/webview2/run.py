#!/usr/bin/env python3
"""Rhino WebView2 test suite: runs rhino_wv2_tests.py inside Rhino 8 or 9 with one
WebView2 choice (RHINO_WEBVIEW=native or edge), on a hidden headless GNOME screen so
the desktop is left alone, and screenshots Rhino's own web panels.

  tests/webview2/run.py --version 8 --mode native --prefix PREFIX [--wine WINE] [--out DIR]

PREFIX should be a test copy of a Rhino prefix: Rhino is started in it and stopped
with wineserver -k at the end. Exits 0 when every test passed.
"""
import argparse, json, os, re, shutil, signal, subprocess, sys, time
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
    StartupCommands in its settings file). Returns the settings file, its original text, to put back,
    and the text to write."""
    files = list(prefix.glob("drive_c/users/*/AppData/Roaming/McNeel/Rhinoceros/%s.0/settings/"
                             "settings-Scheme__Default.xml" % version))
    if not files:
        sys.exit("no Rhino %s settings file in %s: start this Rhino once first" % (version, prefix))
    f = files[0]
    original = f.read_bytes()
    text = original.decode("utf-8-sig")
    nl = "\r\n" if "\r\n" in text else "\n"
    # a run that was killed leaves its command behind: then every start would run the tests
    text = re.sub(r"[ \t]*<entry key=\"StartupCommands\">[^<]*rhino_wv2_tests\.py</entry>\r?\n", "", text)
    original = (b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b"") + text.encode("utf-8")
    entry = '<entry key="StartupCommands">%s</entry>' % command.replace("&", "&amp;").replace("<", "&lt;")
    if '<child key="General">' in text:
        text = text.replace('<child key="General">', '<child key="General">' + nl + '        ' + entry, 1)
    elif '<child key="Options">' in text:
        text = text.replace('<child key="Options">', '<child key="Options">' + nl + '      <child key="General">'
                            + nl + '        ' + entry + nl + '      </child>', 1)
    else:
        sys.exit("no Options section in " + str(f))
    return f, original, (b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b"") + text.encode("utf-8")


def exit_on_signals():
    """Ended early (kill, a closed terminal), a test still has to run its cleanup, which puts Rhino's
    settings back and stops the screen: processes left behind outlive it for days. "timeout" sends its
    signal twice (to the process and to its group), so only the first one counts."""
    def ended(n, _):
        for sig in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, lambda *_: None)
        sys.exit("ended by signal %d" % n)
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, ended)


def screenshot(env, png):
    subprocess.run([sys.executable, str(HERE / "xshot.py"), "shot", str(png)], env=env, capture_output=True)


def send_input(env, ready, out):
    """An input step of the test script: presses "w" (up to three times) in the window it names and clicks at the
    point it gives, with X events, and notes the window's X event mask. On the hidden screen
    mutter takes the X focus back after a key and its pointer clicks don't reach Wine, so the
    window is activated for the key and the click is sent to the window (XSendEvent, which X
    delivers only if the window selects ButtonPress, as the real click would need)."""
    want = json.loads(ready.read_text())
    sent = {"window": None, "mask": None}
    for _ in range(10):  # a window made top-level again may take a moment to be mapped
        found = subprocess.run([sys.executable, str(HERE / "xshot.py"), "mask", want["title"]], env=env,
                               capture_output=True, text=True).stdout.split()
        if found:
            break
        time.sleep(1)
    if found:
        wid, m = str(int(found[0], 16)), int(found[1], 16)
        sent["window"] = found[0]
        sent["keys"], sent["buttons"] = bool(m & 0x1), bool(m & 0x4)  # KeyPressMask, ButtonPressMask
        sent["mask"] = "%s (keys %s, buttons %s)" % (found[1], "yes" if m & 0x1 else "NO",
                                                     "yes" if m & 0x4 else "NO")
        def xd(*a):  # (a window mutter never activates must not hang the run)
            try:
                subprocess.run(["xdotool", *a], env=env, capture_output=True, timeout=15)
            except subprocess.TimeoutExpired:
                sent.setdefault("timeouts", []).append(a[0])
        if want.get("probe"):  # X gives keys to the window under the pointer: over a page they must get past it
            xd("mousemove", "--sync", *map(str, want["probe"]))
        for _ in range(3):  # mutter sometimes takes the focus before the key; one "w" must arrive
            xd("windowactivate", "--sync", wid)
            time.sleep(0.3)
            xd("key", "w")
            time.sleep(0.3)
        xd("mousemove", "--sync", str(want["x"]), str(want["y"]))
        time.sleep(0.3)
        xd("click", "--window", wid, "1")
        time.sleep(1)
        screenshot(env, out / (ready.stem + ".png"))
        if want.get("xtree"):  # every X window, for a step that failed
            with open(out / (ready.stem + ".xtree.txt"), "w") as f:
                try:
                    subprocess.run([sys.executable, str(HERE / "xshot.py"), "xtree"], env=env, stdout=f,
                                   stderr=subprocess.STDOUT, timeout=60)
                except subprocess.TimeoutExpired:
                    f.write("timed out\n")
            with open(out / (ready.stem + ".pixels.txt"), "w") as f:
                try:
                    subprocess.run([sys.executable, str(HERE / "xshot.py"), "pixels"], env=env, stdout=f,
                                   stderr=subprocess.STDOUT, timeout=60)
                except subprocess.TimeoutExpired:
                    f.write("timed out\n")
        if want.get("probe"):  # the screen's pixel there (the page's colour if it shows)
            try:
                from PIL import Image
                with Image.open(out / (ready.stem + ".png")) as im:
                    sent["pixel"] = list(im.convert("RGB").getpixel(tuple(want["probe"])))
            except (ImportError, OSError, IndexError) as e:
                sent["pixel"] = None
                sent["pixel_error"] = str(e)
    else:
        sent["tree"] = subprocess.run([sys.executable, str(HERE / "xshot.py"), "tree"], env=env,
                                      capture_output=True, text=True).stdout
        screenshot(env, out / (ready.stem + ".png"))
    done = ready.with_suffix(".done")
    done.with_suffix(".tmp").write_text(json.dumps(sent))
    done.with_suffix(".tmp").rename(done)
    ready.unlink()
    return sent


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
    exit_on_signals()
    envfile = out / "screen.env"
    envfile.unlink(missing_ok=True)
    inner = out / "screen-inner.sh"
    inner.write_text('#!/bin/sh\nxdpyinfo >/dev/null 2>&1\n'
                     '{ echo "DISPLAY=$DISPLAY"; echo "XAUTHORITY=$XAUTHORITY"; '
                     'echo "DBUS_SESSION_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS"; } > "$1.tmp" && mv "$1.tmp" "$1"\n'
                     'exec sleep infinity\n')
    inner.chmod(0o755)
    # links that Rhino opens go to xdg-open (mail: xdg-email), and from there to the browser on the user's own
    # desktop: a stand-in, first in PATH, notes the address in opened-links.txt instead
    bindir = out / "bin"
    bindir.mkdir(exist_ok=True)
    for name in ("xdg-open", "xdg-email"):
        opener = bindir / name
        opener.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "' + str(out / "opened-links.txt") + '"\n')
        opener.chmod(0o755)
    path = str(bindir) + os.pathsep + os.environ.get("PATH", os.defpath)
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY")}
    env["PATH"] = path
    log = open(out / "mutter.log", "wb")
    # Rhino gets this screen's own bus too, or it could reach the desktop's programs over the user's;
    # it starts no services: a second xdg-document-portal would take over the
    # desktop's /run/user/N/doc and remove it at the end, and then no Flatpak app starts
    conf = out / "bus.conf"
    conf.write_text('<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" '
                    '"http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">\n<busconfig><type>session</type>'
                    '<listen>unix:tmpdir=/tmp</listen><auth>EXTERNAL</auth><policy context="default"><allow send_destination="*" eavesdrop="true"/>'
                    '<allow eavesdrop="true"/><allow own="*"/></policy></busconfig>\n')
    proc = subprocess.Popen(["dbus-run-session", "--config-file=" + str(conf), "--", "mutter", "--wayland", "--headless",
                             "--virtual-monitor", "1920x1080", "--wayland-display", "wv2test-wl-%d" % os.getpid(),
                             "--", str(inner), str(envfile)],
                            env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        for _ in range(60):
            if envfile.exists():
                return proc, dict((l.split("=", 1) for l in envfile.read_text().split()), PATH=path)
            time.sleep(0.5)
    except BaseException:
        stop(proc)
        raise
    stop(proc)
    sys.exit("the hidden screen did not start; see " + str(out / "mutter.log"))


def stop(proc):
    """Stops the hidden screen: dbus-run-session, mutter and everything they started.
    start_screen() puts them in a session of their own, so every process in it has
    proc.pid as its process group, even mutter after dbus-run-session has exited (it
    then keeps the screen's name and lock, and the next run's screen fails to start).
    Signals the group, waits until no member is left, and kills what's left."""
    def members():
        found = []
        for p in filter(str.isdigit, os.listdir("/proc")):
            try:
                fields = open("/proc/%s/stat" % p).read().rsplit(")", 1)[1].split()
            except (OSError, IndexError):
                continue
            if int(fields[2]) == proc.pid and fields[0] != "Z":   # pgrp, state
                found.append(int(p))
        return found
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except OSError:
            pass
        try:
            proc.wait(5)
        except Exception:
            pass
        end = time.time() + 10
        while time.time() < end and members():
            time.sleep(0.2)
        if not members():
            return
    print("warning: the hidden screen's processes %s did not exit" % members(), file=sys.stderr)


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
    if a.wine:
        a.wine = os.path.abspath(a.wine)  # the launcher starts it from Rhino's own folder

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
    settings_file, settings_text, settings_run = add_startup_command(prefix, a.version, run_cmd)
    crash = list(prefix.glob("drive_c/users/*/Desktop/RhinoDotNetCrash.txt"))
    crash_before = {str(c): c.stat().st_mtime for c in crash}

    env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY",)}
    env.update({"RHINO_CRASH_WINDOW": "0", "RHINO_PREFIX": str(prefix), "RHINO_WEBVIEW": a.mode, "RHINO_VERSION": a.version,
                "WV2HOST_LOG": str(out / "wv2host.log")})
    wine = a.wine or config_wine()
    wine_dir = str(Path(wine).resolve().parent.parent)  # bin/wine -> the Wine folder
    if a.wine:
        env["WINE"] = a.wine
    ws = Path(wine).with_name("wineserver")
    env["RHINO_WINESERVER"] = str(ws if ws.exists() else Path(wine).parent / "server/wineserver")
    wineserver = env["RHINO_WINESERVER"]

    summary = {"version": a.version, "mode": a.mode, "steps": {}, "processes": []}
    results = tdir / "results.json"
    screen = rhino = None
    exit_on_signals()
    try:
        settings_file.write_bytes(settings_run)
        screen, senv = start_screen(out)
        env.update(senv)
        t0 = time.time()
        rhino = subprocess.Popen([str(LAUNCHER), "--version", a.version, "/nosplash"],
                                 env=env, stdout=open(out / "rhino.log", "wb"), stderr=subprocess.STDOUT)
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
            for ready in sorted(tdir.glob("input-*.ready")):
                summary.setdefault("input", {})[ready.stem[6:]] = send_input(env, ready, out)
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
        if rhino:
            wenv = dict(env, WINEPREFIX=str(prefix))
            subprocess.run([wineserver, "-k"], env=wenv, capture_output=True)
            try:
                rhino.wait(30)
            except subprocess.TimeoutExpired:
                rhino.kill()
        if screen:
            stop(screen)

    if results.exists():
        r = json.loads(results.read_text())
        summary["rhino"], summary["results"], summary["api_done"] = r["rhino"], r["results"], r["done"]
        if (tdir / "capture.png").exists():
            shutil.copy(tdir / "capture.png", out / "capture.png")
        for f in tdir.glob("windows-*.txt"):  # window dumps of a failed step
            shutil.copy(f, out / f.name)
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
    unchecked = [t["name"] for t in summary["results"] if t["ok"] and "NOT CHECKED" in str(t["detail"])]
    if unchecked:
        print("  passed, but only in part (NOT CHECKED above): " + "; ".join(unchecked))
    for step, s in summary["steps"].items():
        print("  UI   %-62s %s" % (step, s["processes"]))
    for step, s in summary.get("input", {}).items():
        print("  X    %-62s %s%s" % ("input " + step, s["mask"], ", pixel %s" % (s["pixel"],) if "pixel" in s else ""))
    print("  browser processes as expected (%s only): %s" % (expect, summary["browser_ok"]))
    print("  crash log written: %s" % (summary["crash_log"] or "no"))
    ok = summary["api_done"] and not failed and summary["browser_ok"] and not summary["crash_log"] \
        and len(summary["steps"]) == len(STEPS) and "error" not in summary
    print("RESULT", "PASS" if ok else "FAIL", "-", out)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
