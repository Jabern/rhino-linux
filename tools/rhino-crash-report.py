#!/usr/bin/env python3
"""After Rhino ends: did it crash, in which part, and a report the user can send.

  rhino-crash-report.py --prefix PREFIX --log LOG --since EPOCH [--exit-status N]
                        [--info KEY=VALUE ...] [--out FILE]

Prints JSON: crashed, part (webview, wpf, graphics, plugin, unknown), sure, plugin,
evidence, title, report, issue_url. With --out, also writes the report there. The part is
a guess from Rhino's crash file and Wine's log; "sure" is false when only the log hints at
it. User names, email addresses, the computer name and paths outside Rhino, Wine and
Windows are taken out of the report.
"""
import argparse, getpass, json, os, pwd, re, socket, struct, sys, time, urllib.parse
from pathlib import Path

ISSUES = "https://github.com/Jabern/rhino-linux/issues/new"
URL_MAX = 7500      # GitHub refuses longer addresses (about 8 KB)
LOG_LINES = 60

# (part, pattern), first match wins; for Rhino's crash file, then for Wine's crash output
RULES = [
    ("webview", re.compile(r"CoreWebView2|WebView2|webview2loader|wv2host|msedgewebview2", re.I)),
    ("wpf", re.compile(r"Windows\.Media\.Composition|HwndTarget(?!\.HandleMessage)|0x8898[0-9a-f]{4}|wpfgfx|milcore|UCEERR", re.I)),
    ("graphics", re.compile(r"\bd3d(9|11)\b|\bdxgi\b|dxvk|nvoglv|libGLX|libnvidia-gl|radeonsi|opengl32|"
                            r"winevulkan|VK_ERROR|\bzink\b", re.I)),
]
NOT_PLUGINS = re.compile(r"^(System|MS|Microsoft|Rhino\w*|Eto|McNeel|Ed|Interop|Internal|Windows|Accessibility|"
                         r"Grasshopper\w*|GH_IO|RMA|DynamicClass|ZooClient|CloudZoo\w*|IronPython|Python|GhPython|Mono|"
                         r"Newtonsoft|Xceed|SharpDX|Jint|lambda_method\d*|InvokeStub_\w*)\b")
# Wine's and .NET's own crash lines, not a script or library that prints similar words
FAULT = re.compile(r"^(?:wine: Unhandled |Unhandled exception: |Unhandled exception\. |terminate called |"
                   r"(?:[0-9a-f]+:)*err:(?:seh|virtual):.*(?:virtual_setup_exception|stack overflow|nested exception))", re.M)
TOP_FRAMES = 6          # what failed is at the top of the stack; below is who called it
# Rhino can end with status 0 after a crash. Then the crash file must be this fresh (s):
# an older one is another Rhino's, or from a crash this one survived.
CRASH_TO_EXIT = 30
LOG_END = 300           # lines; Wine's crash output further up isn't why Rhino ended


def read(path, limit=2_000_000):
    try:
        data = Path(path).read_bytes()[-limit:]
    except OSError:
        return ""
    if data[:2] == b"\xff\xfe":
        return data.decode("utf-16", "replace")
    return data.decode("utf-8", "replace").lstrip("\ufeff")


def newest(prefix, name, oldest, claims):
    """The newest NAME on the prefix's desktop written since OLDEST. Prefixes share the desktop, so with several Rhinos open each file counts for
    the first one that ends: claims is a folder that remembers them."""
    found = []
    for f in Path(prefix).glob("drive_c/users/*/Desktop/" + name):
        try:
            found.append((f.stat().st_mtime_ns, f))
        except OSError:
            pass
    found = [x for x in found if x[0] / 1e9 >= oldest]
    if not found:
        return None
    mtime, f = max(found)
    if claims:
        for old in Path(claims).glob("claimed-*"):
            try:
                if old.stat().st_mtime < time.time() - 86400:
                    old.unlink()
            except OSError:
                pass        # another Rhino's watcher removed it
        try:
            os.close(os.open(Path(claims) / ("claimed-%s-%d" % (name, mtime)), os.O_CREAT | os.O_EXCL, 0o600))
        except FileExistsError:
            return None
    return f


def dump_text(path):
    """What Rhino's minidump says about a crash outside .NET: "exception 0x... in MODULE";
    "" for none, or for a .NET exception."""
    if not path:
        return ""
    try:
        data = path.read_bytes()
        magic, _, count, rva = struct.unpack_from("<4sIII", data, 0)
        if magic != b"MDMP":
            return ""
        streams = {t: r for t, _, r in (struct.unpack_from("<III", data, rva + 12 * i) for i in range(count))}
        code, _, _, address = struct.unpack_from("<IIQQ", data, streams[6] + 8)
        if code == 0xE0434352:      # a .NET exception: the text file has it
            return ""
        n, = struct.unpack_from("<I", data, streams[4])
        for i in range(n):
            base, size, _, _, name = struct.unpack_from("<QIIII", data, streams[4] + 4 + 108 * i)
            if base <= address < base + size:
                length, = struct.unpack_from("<I", data, name)
                module = data[name + 4:name + 4 + length].decode("utf-16-le", "replace").replace("\\", "/").split("/")[-1]
                return "exception 0x%08x in %s (+0x%x)" % (code, module, address - base)
        return "exception 0x%08x at 0x%x" % (code, address)
    except (OSError, struct.error, KeyError):
        return "a crash dump that could not be read"


def fault_output(log):
    """Wine's crash output: from the first fault line on (registers, backtrace, modules)."""
    lines = log.splitlines()
    for i, line in enumerate(lines):
        if FAULT.search(line):
            return "\n".join(l for l in lines[i:i + 80] if ":fixme:" not in l and not l.startswith("fixme:"))
    return ""


def split_stack(crash):
    """(the text above the first stack frame, the frames)"""
    lines = crash.splitlines()
    first = next((i for i, l in enumerate(lines) if re.match(r"\s*at \S", l)), len(lines))
    return "\n".join(lines[:first]), [l.strip() for l in lines[first:] if re.match(r"\s*at \S", l)]


def plugin_frame(frames):
    """(index, name) of the first frame that isn't .NET's or Rhino's; (None, "")"""
    for i, frame in enumerate(frames):
        m = re.match(r"at ([\w.`+<>]+)", frame)
        if m and not NOT_PLUGINS.match(m.group(1)):
            return i, m.group(1).split(".")[0]
    return None, ""


def rule_hit(text):
    hits = [(m.start(), part) for part, rx in RULES for m in [rx.search(text)] if m]
    if not hits:
        return None
    start, part = min(hits)
    return part, text[text.rfind("\n", 0, start) + 1:].split("\n", 1)[0].strip()[:200]


def analyse(prefix, log_path, since, exit_status=0, ended=None, claims=None):
    ended = time.time() if ended is None else ended
    oldest = since if exit_status > 0 else max(since, ended - CRASH_TO_EXIT)
    text = newest(prefix, "RhinoDotNetCrash.txt", oldest, claims)
    crash = read(text).strip() if text else ""
    dump = dump_text(newest(prefix, "RhinoCrashDump.dmp", oldest, claims))
    # helpers crash too, and Rhino goes on: Wine's output only counts at the end of the log
    # and if Rhino failed by itself (a negative status: a signal, as from --stop)
    wine = fault_output("\n".join(read(log_path).splitlines()[-LOG_END:])) if exit_status > 0 else ""
    fault = "\n".join(x for x in (dump and "Rhino's crash dump: " + dump, wine) if x)
    res = {"crashed": bool(crash or fault), "part": "unknown", "sure": False, "plugin": "", "evidence": "",
           "exit_status": exit_status, "crash": crash, "fault": fault}
    if not res["crashed"]:
        return res
    head, frames = split_stack(crash)
    at, plugin = plugin_frame(frames)
    top = frames[:TOP_FRAMES if at is None else min(at, TOP_FRAMES)]    # what the plug-in called, if there is one
    backtrace = wine.split("Modules:")[0]
    if not plugin:
        m = re.search(r"\b([\w-]+\.(?:rhp|gha))\b", backtrace, re.I)
        plugin = m.group(1) if m and not crash else ""
    res["plugin"] = plugin
    for where, sure in (("" if at == 0 else "\n".join([head] + top), not plugin), (dump, not plugin)):
        hit = rule_hit(where)
        if hit:
            res.update(part=hit[0], evidence=hit[1], sure=sure)
            return res
    if plugin:
        res.update(part="plugin", evidence=plugin, sure=at == 0)
        return res
    hit = rule_hit("\n".join(frames)) or rule_hit(backtrace)
    if hit:
        res.update(part=hit[0], evidence=hit[1])
    return res


# Paths that are the same on everyone's computer stay readable; every other path is taken
# out, with the rest of its line, since names with spaces have no clear end.
SAFE = re.compile(r"(?<![\w])(?:c:[\\/]+(?:Program Files(?: \(x86\))?|windows(?![\\/]+temp)|ProgramData[\\/]+McNeel)"
                  r"|[a-z]:[\\/]+BuildAgent|/(?:usr|app|lib|lib64)|/_)[\\/]"
                  r"(?:(?!\.\.)[\w .()+\-\\/])*?\.(?:dll|exe|so(?:\.\d+)*|cs|rhp|gha|drv|sys|py|json|conf|cpp|c|h)\b", re.I)
PATHS = re.compile(r"(?:file:/+"
                   r"|(?<![a-z])[a-z]:[\\/]"
                   r"|(?<![\w\\.)])\\\\*[\w?.$]"
                   r"|(?<![\w\\/])(?:\.\.?|~|%\w+%|\$\{?HOME\}?|\w+)\\+[\w.]"
                   r"|(?<![\w\\/])(?:\.\.?|~|%\w+%|\$\{?HOME\}?)/"
                   r"|/(?:home|root|mnt|media|run|srv|tmp|var|opt|data|etc|dev|proc|usr|app)/"
                   r"|(?<![\w/.\\<>:-])/[^\s/]+/).*", re.I)
FILES = re.compile(r"[^\"<>|:*?\r\n]+(\.(?:3dm\w*|3mf|3ds|rws|rhl|rui|gh|ghx|ghdata|dwg|dxf|dgn|stp|step|igs|iges|sat|x_t|stl|obj|mtl|fbx|"
                   r"gltf|glb|usdz?|usda|usdc|skp|ply|blend|max|c4d|pdf|rvt|ifc|ai|eps|svg|psd|png|jpe?g|webp|tiff?|bmp|hdr|exr|"
                   r"csv|txt|md|rtf|docx?|xlsx?|pptx?|xml|json|html?|py|cs|vb|zip|7z|rar|log|bak|tmp))\b", re.I)
KEEP_FILES = re.compile(r"\bRhinoDotNetCrash\.txt\b|\bRhinoCrashDump\.\w+", re.I)
PUBLIC_HOSTS = re.compile(r"(?:^|\.)(?:mcneel\.com|rhino3d\.com|rhino3d\.education|food4rhino\.com|github\.com|microsoft\.com|"
                          r"google\.com|openai\.com|anthropic\.com|w3\.org)$", re.I)
SECRETS = re.compile(r"\b(authorization|bearer|\w*token|\w*password|passwd|\w*secret|api[_-]?key|licen[sc]e key)\b(\s*[:= ]\s*).+", re.I)
FRAME = re.compile(r"^\s*at [^\s(]+\(")


def redact_line(line, names):
    kept = []

    def keep(text):
        kept.append(text)
        return "\x01%d\x02" % (len(kept) - 1)

    line = SAFE.sub(lambda m: keep(m.group(0)), line)
    if FRAME.match(line):       # code; only its source file can name anything of the user's
        line = re.sub(r"\) in (?!\x01).*?(:line \d+)?\s*$", lambda m: ") in <path>" + (m.group(1) or ""), line)
    else:
        line = KEEP_FILES.sub(lambda m: keep(m.group(0)), line)
        line = re.sub(r"[\w.+%-]+@[\w-]+\.[\w.-]+", "<email>", line)
        line = re.sub(r"\bpack://\S+", lambda m: keep(m.group(0)), line)
        line = re.sub(r"\b(?:smb|s?ftp|nfs|davs?)://.*", "<address>", line, flags=re.I)
        line = re.sub(r"\b(?!file:)([a-z][a-z0-9+.-]+)://([^\s\"'<>]*)", url_kept(keep), line, flags=re.I)
        line = re.sub(r"(licen[sc]ed to|registered to|logged in as|signed in as)\b.*", r"\1 <user>", line, flags=re.I)
        line = SECRETS.sub(r"\1\2<removed>", line)
        line = re.sub(r"[^\"\n]* - (Rhino(?:ceros)? ?\d*)\b", r"<file> - \1", line)
        line = PATHS.sub("<path>", line)
        line = FILES.sub(r"<file>\1", line)
        line = re.sub(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))(?:\.\d{1,3}){2,3}\b", "<address>", line)
        for name, sub in names:
            # part of a longer word too (jane_doe2), unless the name is short
            edge = (r"(?<![^\W\d_])", r"(?![^\W\d_])") if len(name) < 4 else ("", "")
            line = re.sub(edge[0] + re.escape(name) + edge[1], sub, line, flags=re.I)
    return re.sub("\x01(\\d+)\x02", lambda m: kept[int(m.group(1))], line)


def url_kept(keep):
    def sub(m):
        host = re.split(r"[/?#]", m.group(2))[0].split("@")[-1]
        return keep("%s://%s" % (m.group(1), host if PUBLIC_HOSTS.search(host.split(":")[0]) else "<address>"))
    return sub


def redact(text, user=None, host=None, full_name=None):
    """Takes out what identifies the user: names, email addresses, paths and file names."""
    user = getpass.getuser() if user is None else user
    host = socket.gethostname() if host is None else host
    if full_name is None:
        try:
            full_name = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0]
        except KeyError:
            full_name = ""
    names = [(full_name, "<user>"), (user, "<user>"), (host, "<computer>"), (host.split(".")[0], "<computer>"),
             (host[:15], "<computer>")] + [(word, "<user>") for word in re.findall(r"\w{3,}", full_name)]
    generic = {"root", "user", "wine", "rhino", "linux", "localhost", "system", "line", "windows", "cachyos", "archlinux",
               "arch", "fedora", "ubuntu", "debian", "pop-os", "nixos", "computer", "path", "file", "graphics", "crash"}
    names = [(n, sub) for n, sub in names if len(n) > 1 and n.lower() not in generic]
    text = text.replace("\x01", "").replace("\x02", "")
    return "\n".join(redact_line(line, names) for line in text.split("\n"))


NAMES = {"webview": "web panels (WebView2)", "wpf": "panels and windows (WPF)", "graphics": "3D graphics",
         "plugin": "a plug-in", "unknown": "unknown part"}


def title_of(res, info):
    what = res["plugin"] if res["part"] == "plugin" else NAMES[res["part"]]
    first = next((l for l in res["crash"].splitlines() if "Exception" in l), "")
    m = re.search(r"([A-Za-z]+Exception)\b", first.replace("UNHANDLED EXCEPTION", ""))
    return "Crash: Rhino %s, %s%s" % (info.get("Rhino", "?"), what, ", " + m.group(1) if m else "")


def report(res, info, log="", limit=None):
    """Markdown. limit shortens the crash text for the issue's address."""
    crash, fault = res["crash"], res["fault"]
    out = ["**What were you doing when Rhino closed?**", "", "(please write a line here)", "", "**Crash**", "",
           "- Part: %s%s" % (NAMES[res["part"]], "" if res["sure"] else " (a guess)")]
    if res["plugin"]:
        out.append("- Plug-in in the crash: " + res["plugin"])
    out += ["- %s: %s" % kv for kv in info.items()]
    for name, text in (("Rhino's crash file", crash), ("Crash dump and Wine's output", fault),
                       ("Last log lines", "\n".join(log.splitlines()[-LOG_LINES:]))):
        if text:
            if limit is not None and len(text) > limit:
                text = text[:limit] + "\n... (shortened; the saved report has all of it)"
            out += ["", "**%s**" % name, "```text", text.replace("```", "'''"), "```"]
            if limit is not None and name == "Rhino's crash file":
                break       # the address has room for one of them
    return redact("\n".join(out) + "\n")


def issue_url(res, info):
    title = redact(title_of(res, info))
    limit = 5000
    while True:
        url = ISSUES + "?" + urllib.parse.urlencode({"title": title, "body": report(res, info, limit=limit)})
        if len(url) <= URL_MAX or limit <= 0:
            return url[:URL_MAX] if limit <= 0 else url
        limit -= 250


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--since", type=float, required=True)
    ap.add_argument("--exit-status", type=int, default=0)
    ap.add_argument("--info", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--out")
    a = ap.parse_args()
    info = dict(kv.split("=", 1) for kv in a.info if "=" in kv)
    res = analyse(a.prefix, a.log, a.since, a.exit_status)
    if res["crashed"]:
        text = report(res, info, read(a.log))
        res.update(title=redact(title_of(res, info)), report=text, issue_url=issue_url(res, info))
        if a.out:
            Path(a.out).write_text(text)
    json.dump(res, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
