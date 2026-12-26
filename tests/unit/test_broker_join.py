#!/usr/bin/env python3
"""rhino-broker.py join: runs the command here without a broker and leaves a broker for
later launches, and runs it in the broker's instance when there is one. Needs no Wine."""
import fcntl, os, socket, subprocess, sys, tempfile, time
from pathlib import Path

BROKER = Path(__file__).resolve().parents[2] / "tools" / "rhino-broker.py"
fail = 0


def check(what, ok):
    global fail
    print(("PASS " if ok else "FAIL ") + what)
    fail |= not ok


def broker(*args, **env):
    return subprocess.run([sys.executable, str(BROKER), *args], capture_output=True, text=True,
                          timeout=30, env=dict(os.environ, **env))


# $RHINO_BROKER_CHILD is set only in what a broker runs
SHOW = ["sh", "-c", 'echo "${RHINO_BROKER_CHILD:-here} $MARK"; exit 7']
with tempfile.TemporaryDirectory() as prefix:
    st = os.stat(prefix)
    sock = Path("/tmp/rhino-linux-%d/broker-%x-%x.sock" % (os.getuid(), st.st_dev, st.st_ino))
    os.environ.pop("RHINO_BROKER_CHILD", None)
    try:
        r = broker("join", prefix, "--", *SHOW, MARK="a")
        check("no broker: runs here, with its exit code", (r.stdout, r.returncode) == ("here a\n", 7))
        check("no broker: leaves one for later launches", sock.exists())
        r = broker("join", prefix, "--", *SHOW, MARK="b")
        check("broker: runs there, with its exit code", (r.stdout, r.returncode) == ("1 b\n", 7))
        log = Path(prefix, "log")
        r = broker("join", prefix, "--", "sh", "-c", 'echo x >> "$1"; exit 3', "sh", str(log))
        check("a command that exits with 3 runs once", (log.read_text(), r.returncode) == ("x\n", 3))
        r = broker("run", prefix, "--", *SHOW, MARK="c")
        check("a later launch finds the broker", (r.stdout, r.returncode) == ("1 c\n", 7))
        r = broker("run", prefix, "--", "sh", "-c", "exit 3")
        check("run: a command's 3 isn't the status for no broker", r.returncode == 1)
        subprocess.run(["pkill", "-f", "rhino-broker.py join " + prefix])
        sock.unlink(missing_ok=True)
        r = broker("run", prefix, "--", *SHOW)
        check("run: status 3 without a broker", (r.stdout, r.returncode) == ("", 3))
        # another instance holds the lock and doesn't listen yet
        with open(sock.with_suffix(".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            p = subprocess.Popen([sys.executable, str(BROKER), "join", prefix, "--", *SHOW],
                                 stdout=subprocess.PIPE, text=True)
            time.sleep(1)
            check("join waits for a broker that is just starting", p.poll() is None)
        check("join goes on when that one ended", p.communicate(timeout=30)[0].startswith("here"))
        subprocess.run(["pkill", "-f", "rhino-broker.py join " + prefix])
        # A broker about to leave (here at once, not after 30 s) with a launch that connected
        # just before its socket went out of reach: the test connects to where it moved.
        quick = Path(prefix, "rhino-broker.py")
        source = BROKER.read_text()
        assert source.count("started < 30") == 1
        quick.write_text(source.replace("started < 30", "started < 0"))
        closing = Path(str(sock) + ".closing")
        for launch in (True, False):
            for _ in range(50):  # until the broker of the test before is gone
                if subprocess.run([sys.executable, str(quick), "claim", prefix]).returncode == 0:
                    break
                time.sleep(0.1)
            end = time.monotonic() + 10
            while not closing.exists() and time.monotonic() < end:
                time.sleep(0.01)
            if launch:
                client = ("import runpy, sys; m = runpy.run_path(sys.argv[1]); run = m['run']; "
                          "run.__globals__['paths'] = lambda p: (sys.argv[2], None); "
                          "sys.exit(run(sys.argv[3], ['sh', '-c', 'sleep 1; echo ran; exit 7']))")
                r = subprocess.run([sys.executable, "-c", client, str(quick), str(closing), prefix],
                                   capture_output=True, text=True, timeout=30)
                check("a launch that reaches a leaving broker still runs", (r.stdout, r.returncode) == ("ran\n", 7))
            else:
                time.sleep(1)
                check("a broker with nothing to do leaves nothing behind", not closing.exists() and not sock.exists())
        # A prefix deleted while its broker is idle, with a client that never sends its command
        gone = Path(prefix, "gone")
        gone.mkdir()
        st = os.stat(gone)
        gsock = sock.with_name("broker-%x-%x.sock" % (st.st_dev, st.st_ino))
        quick.write_text(quick.read_text().replace("settimeout(10)", "settimeout(3)"))
        subprocess.run([sys.executable, str(quick), "claim", str(gone)])
        silent = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        silent.connect(str(gsock))
        gone.rmdir()
        with open(gsock.with_suffix(".lock"), "w") as lock:
            ended, end = False, time.monotonic() + 15
            while not ended and time.monotonic() < end:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    ended = True
                except OSError:
                    time.sleep(0.2)
        check("a broker ends when its prefix is deleted and a caller stays silent",
              ended and not gsock.exists() and not Path(str(gsock) + ".closing").exists())
        silent.close()
        subprocess.run(["pkill", "-f", "rhino-broker.py claim " + str(gone)])
        gsock.with_suffix(".lock").unlink(missing_ok=True)
        # The launcher, when another instance took the prefix and doesn't listen yet: it
        # waits and starts Rhino once, here when that one ends.
        root = Path(prefix, "rhino")
        system = root / "drive_c/Program Files/Rhino 9/System"
        system.mkdir(parents=True)
        for f in (system / "Rhino.exe", root / "system.reg", root / "user.reg"):
            f.touch()
        (root / "drive_c/users/me").mkdir(parents=True)
        wine, wlog = Path(prefix, "bin/wine"), Path(prefix, "wine.log")
        wine.parent.mkdir()
        wine.write_text('#!/bin/sh\ncase "$*" in *Rhino.exe*) echo start >> "%s";; esac\nexit 0\n' % wlog)
        wine.chmod(0o755)
        server = wine.with_name("wineserver")
        server.write_text("#!/bin/sh\nexit 0\n")
        server.chmod(0o755)
        st = os.stat(root)
        lock2 = sock.with_name("broker-%x-%x.lock" % (st.st_dev, st.st_ino))
        env = dict(os.environ, FLATPAK_ID="test", RHINO_PREFIX=str(root), WINE=str(wine), RHINO_WINESERVER=str(server),
                   HOME=prefix, XDG_CONFIG_HOME=prefix + "/cfg", XDG_DATA_HOME=prefix + "/data",
                   XDG_CACHE_HOME=prefix + "/cache", RHINO_CRASH_WINDOW="0")
        launcher = [str(BROKER.with_name("rhino-linux")), "--version", "9"]
        with open(lock2, "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            p = subprocess.Popen(launcher, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            time.sleep(1.5)
            check("the launcher waits for an instance that is just starting", p.poll() is None)
        out = p.communicate(timeout=60)[0]
        check("and starts Rhino once when that one ended", wlog.exists() and wlog.read_text() == "start\n")
        if fail:
            print(out[-1500:])
        subprocess.run(["pkill", "-f", "rhino-broker.py claim " + str(root)])
        for f in (lock2, lock2.with_suffix(".sock")):
            f.unlink(missing_ok=True)
    finally:
        subprocess.run(["pkill", "-f", "rhino-broker.py join " + prefix])
        subprocess.run(["pkill", "-f", "rhino-broker.py claim " + prefix])
        sock.unlink(missing_ok=True)
        sock.with_suffix(".lock").unlink(missing_ok=True)
sys.exit(fail)
