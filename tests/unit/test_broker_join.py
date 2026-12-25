#!/usr/bin/env python3
"""rhino-broker.py join: runs the command here without a broker and leaves a broker for
later launches, and runs it in the broker's instance when there is one. Needs no Wine."""
import fcntl, os, subprocess, sys, tempfile, time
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
    finally:
        subprocess.run(["pkill", "-f", "rhino-broker.py join " + prefix])
        sock.unlink(missing_ok=True)
        sock.with_suffix(".lock").unlink(missing_ok=True)
sys.exit(fail)
