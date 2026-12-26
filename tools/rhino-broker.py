#!/usr/bin/env python3
"""Run a prefix's Wine commands in the Flatpak instance that runs its wineserver.

Every `flatpak run` starts a sandbox with its own PID namespace, while all of
them share /tmp, where Wine keeps the wineserver socket. A wineserver signals
its processes by their process ids, which mean nothing in another namespace, so
it refuses processes of other instances. The first launcher of a prefix starts
a broker next to it; later launchers, in other instances (a second Rhino, a
.3dm opened from the file manager, --stop), hand it their command line, and the
broker runs it in its own instance and passes its output and exit code back.

  rhino-broker.py run PREFIX -- CMD [ARG...]
      Run CMD in the broker's instance. Exits with CMD's exit code (1 if it is 3), or 3 when
      no broker runs for PREFIX.
  rhino-broker.py claim PREFIX [LAUNCHER_PID]
      Start the broker for PREFIX in this instance. Exits 0 once it listens,
      or 4 when another instance has one.
  rhino-broker.py join PREFIX -- CMD [ARG...]
      Run CMD where PREFIX's wineserver runs: in the broker's instance, or, when
      there is no broker, here, with a new broker for later launches.
"""

import fcntl
import json
import os
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time

NO_BROKER = 3
OTHER_OWNER = 4
CHILD_ENV = "RHINO_BROKER_CHILD"


def prefix_id(prefix):
    st = os.stat(prefix)
    return "%x-%x" % (st.st_dev, st.st_ino)


def broker_dir():
    """/tmp/rhino-linux-<uid>, which must be ours and private: another user who made it
    first could reach the broker's socket and have it run commands as us."""
    path = "/tmp/rhino-linux-%d" % os.getuid()
    os.makedirs(path, mode=0o700, exist_ok=True)
    st = os.lstat(path)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o700:
        raise OSError("%s is not a private folder of this user" % path)
    return path


def paths(prefix):
    base = os.path.join(broker_dir(), "broker-" + prefix_id(prefix))
    return base + ".sock", base + ".lock"


def wineserver_running(prefix):
    """Whether a wineserver holds the lock of PREFIX's server directory."""
    lock = "/tmp/.wine-%d/server-%s/lock" % (os.getuid(), prefix_id(prefix))
    try:
        fd = os.open(lock, os.O_RDWR)
    except OSError:
        return False
    try:
        # F_GETLK only looks: taking the lock, even briefly, could make a starting
        # wineserver believe another one runs. struct flock on Linux x86_64.
        query = struct.pack("hhxxxxqqixxxx", fcntl.F_WRLCK, os.SEEK_SET, 0, 1, 0)
        l_type = struct.unpack("hhxxxxqqixxxx", fcntl.fcntl(fd, fcntl.F_GETLK, query))[0]
        return l_type != fcntl.F_UNLCK
    except OSError:
        return False
    finally:
        os.close(fd)


# Messages are a kind byte, a length and data: 'o'/'e' output, 'x' exit code.

def send_msg(sock, kind, data):
    sock.sendall(kind + struct.pack("!I", len(data)) + data)


def recv_exact(sock, size):
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise EOFError
        data += chunk
    return data


def recv_msg(sock):
    head = recv_exact(sock, 5)
    return head[:1], recv_exact(sock, struct.unpack("!I", head[1:])[0])


def run(prefix, argv):
    sock_path, _ = paths(prefix)
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(sock_path)
    except OSError:
        return None  # no broker; CMD itself may exit with NO_BROKER's number
    request = {"argv": argv, "cwd": os.getcwd(), "env": dict(os.environ),
               # a step the app can cancel (--prepare): it ends when this caller goes away
               "cancel_with_caller": os.environ.get("RHINO_BROKER_CANCEL") == "1"}
    request["env"][CHILD_ENV] = "1"
    send_msg(sock, b"r", json.dumps(request).encode())
    out = {b"o": sys.stdout.buffer, b"e": sys.stderr.buffer}
    try:
        while True:
            kind, data = recv_msg(sock)
            if kind == b"x":
                return int(data)
            out[kind].write(data)
            out[kind].flush()
    except EOFError:
        return 1


def kill_session(sid, sig):
    """Every process of session sid: what it runs under timeout(1) has a process
    group of its own, which killpg would miss."""
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % entry) as f:
                fields = f.read().rsplit(")", 1)[1].split()
            if int(fields[3]) == sid:
                os.kill(int(entry), sig)
        except (OSError, IndexError, ValueError):
            pass


def serve_client(conn, clients):
    try:
        handle_client(conn)
    finally:
        clients.discard(conn)


def handle_client(conn):
    with conn:
        try:
            conn.settimeout(10)  # a caller sends its command at once
            kind, data = recv_msg(conn)
            conn.settimeout(None)
            request = json.loads(data)
            proc = subprocess.Popen(request["argv"], cwd=request["cwd"], env=request["env"],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, start_new_session=True)
        except Exception as e:
            try:
                send_msg(conn, b"e", ("rhino-broker: %s\n" % e).encode())
                send_msg(conn, b"x", b"1")
            except OSError:
                pass
            return

        if request.get("cancel_with_caller"):
            def watch_caller():
                try:
                    while conn.recv(4096):
                        pass
                except OSError:
                    pass
                if proc.poll() is None:  # the caller went away first: Cancel
                    kill_session(proc.pid, signal.SIGTERM)
                    time.sleep(5)
                    kill_session(proc.pid, signal.SIGKILL)
            threading.Thread(target=watch_caller, daemon=True).start()

        def relay(stream, kind):
            for chunk in iter(lambda: stream.read1(65536), b""):
                try:
                    send_msg(conn, kind, chunk)
                except OSError:
                    pass  # the caller went away; the command keeps running

        threads = [threading.Thread(target=relay, args=(proc.stdout, b"o"), daemon=True),
                   threading.Thread(target=relay, args=(proc.stderr, b"e"), daemon=True)]
        for t in threads:
            t.start()
        code = proc.wait()
        for t in threads:
            t.join()
        try:
            send_msg(conn, b"x", str(code).encode())
        except OSError:
            pass


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def serve(prefix, server, lock_fd, ready_fd, owner=None):
    clients = set()  # connections accepted and not finished, from before their command starts
    sock_path, _ = paths(prefix)
    os.write(ready_fd, b"1")
    os.close(ready_fd)
    started = time.monotonic()

    def running():
        try:
            return wineserver_running(prefix)
        except OSError:  # the prefix was deleted
            return False

    def watch():
        # Leave once the wineserver ended and nothing runs for a caller, so that
        # this Flatpak instance can end too; give the launcher time to start it.
        while True:
            time.sleep(2)
            if time.monotonic() - started < 30:
                continue
            # the launcher that claimed it may still be getting ready (a download,
            # precompiling) before any Wine process runs
            if owner and alive(owner):
                continue
            if clients or running():
                continue
            # Out of reach first, so that no launch connects from here on, then a look
            # at whether one just did: it would be lost if this process ended now.
            closing = sock_path + ".closing"
            try:
                os.rename(sock_path, closing)
            except OSError:
                closing = None
            time.sleep(0.5)
            busy = clients or running()
            if closing:
                try:
                    os.rename(closing, sock_path) if busy else os.unlink(closing)
                except OSError:  # /tmp was cleaned
                    pass
            if busy:
                continue
            os._exit(0)

    threading.Thread(target=watch, daemon=True).start()
    while True:
        conn, _ = server.accept()
        clients.add(conn)
        threading.Thread(target=serve_client, args=(conn, clients), daemon=True).start()


def claim(prefix, owner=None):
    sock_path, lock_path = paths(prefix)
    lock_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(lock_fd)
        return OTHER_OWNER
    try:
        os.unlink(sock_path)  # left over by a broker that did not exit cleanly
    except OSError:
        pass
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(sock_path)
    server.listen(16)

    ready_r, ready_w = os.pipe()
    if os.fork():
        os.close(ready_w)
        ok = os.read(ready_r, 1) == b"1"
        return 0 if ok else 1
    # the broker: detach from the launcher, keep the lock and the socket
    os.close(ready_r)
    os.setsid()
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    serve(prefix, server, lock_fd, ready_w, owner)


def join(prefix, argv):
    for _ in range(30):
        code = run(prefix, argv)
        if code is not None:
            return code
        if claim(prefix) != OTHER_OWNER:
            break
        time.sleep(0.1)  # another instance's broker is just starting or ending
    os.execvp(argv[0], argv)


def main():
    if len(sys.argv) >= 5 and sys.argv[1] == "join" and sys.argv[3] == "--":
        try:
            broker_dir()
        except OSError as e:
            sys.stderr.write("rhino-broker: %s\n" % e)
            os.execvp(sys.argv[4], sys.argv[4:])
        return join(sys.argv[2], sys.argv[4:])
    if len(sys.argv) >= 3 and sys.argv[1] in ("claim", "run"):
        try:
            broker_dir()
        except OSError as e:  # the launcher then runs Rhino itself, without a broker
            sys.stderr.write("rhino-broker: %s\n" % e)
            return NO_BROKER if sys.argv[1] == "run" else 1
    if len(sys.argv) >= 3 and sys.argv[1] == "claim":
        owner = int(sys.argv[3]) if len(sys.argv) >= 4 and sys.argv[3].isdigit() else None
        return claim(sys.argv[2], owner)
    if len(sys.argv) >= 5 and sys.argv[1] == "run" and sys.argv[3] == "--":
        code = run(sys.argv[2], sys.argv[4:])
        if code is None:
            return NO_BROKER
        return 1 if code == NO_BROKER else code  # the launcher would start Rhino again
    sys.stderr.write(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
