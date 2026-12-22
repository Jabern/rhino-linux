#!/usr/bin/env python3
"""After Rhino ends: did it crash, in which part, and a report the user can send.

  rhino-crash-report.py --prefix PREFIX --log LOG --since EPOCH [--exit-status N]
                        [--info KEY=VALUE ...] [--out FILE]

Prints JSON: crashed, part (webview, wpf, graphics, plugin, unknown), sure, plugin,
evidence, title, report, issue_url. With --out, also writes the report there. The part is
a guess from Rhino's crash file and Wine's log; "sure" is false when only the log hints at
it. The report has no user name, email address, computer name or file names of the user's.
"""
import argparse, getpass, json, re, socket, struct, sys, urllib.parse
from pathlib import Path

ISSUES = "https://github.com/Jabern/rhino-linux/issues/new"
URL_MAX = 7500      # GitHub refuses longer addresses (about 8 KB)
LOG_LINES = 60

# (part, pattern), first match wins; for Rhino's crash file, then for Wine's crash output
RULES = [
    ("webview", re.compile(r"CoreWebView2|WebView2|webview2loader|wv2host|msedgewebview2", re.I)),
    ("wpf", re.compile(r"Windows\.Media\.Composition|HwndTarget|0x8898[0-9a-f]{4}|wpfgfx|milcore|UCEERR", re.I)),
    ("graphics", re.compile(r"\bd3d(9|11)\b|\bdxgi\b|dxvk|nvoglv|libGLX|libnvidia-gl|radeonsi|opengl32|"
                            r"winevulkan|VK_ERROR|\bzink\b", re.I)),
]
NOT_PLUGINS = re.compile(r"^(System|MS|Microsoft|Rhino|RhinoWindows|RhinoInside|RhinoMac|Eto|McNeel|Ed|Interop|"
                         r"Internal|Windows|Accessibility|Grasshopper|GH_IO|RMA|DynamicClass)\b")
FAULT = re.compile(r"Unhandled exception|unhandled page fault|virtual_setup_exception|stack overflow|"
                   r"Unhandled Exception|terminate called|Assertion .* failed", re.I)


def read(path, limit=2_000_000):
    try:
        data = Path(path).read_bytes()[-limit:]
    except OSError:
        return ""
    if data[:2] == b"\xff\xfe":
        return data.decode("utf-16", "replace")
    return data.decode("utf-8", "replace").lstrip("\ufeff")


def crash_file(prefix, since):
    """Rhino's own .NET crash file, if it was written after this start."""
    found = [f for f in Path(prefix).glob("drive_c/users/*/Desktop/RhinoDotNetCrash.txt") if f.stat().st_mtime >= since]
    return read(max(found, key=lambda f: f.stat().st_mtime)) if found else ""


def dump_file(prefix, since):
    """What Rhino's minidump says about a crash outside .NET, if one was written after this
    start: "exception 0x... in MODULE"; "" for none, or for a .NET exception."""
    found = [f for f in Path(prefix).glob("drive_c/users/*/Desktop/RhinoCrashDump.dmp") if f.stat().st_mtime >= since]
    if not found:
        return ""
    data = max(found, key=lambda f: f.stat().st_mtime).read_bytes()
    try:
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
    except (struct.error, KeyError):
        return "a crash dump that could not be read"


def fault_output(log):
    """Wine's crash output: from the first fault line on (registers, backtrace, modules)."""
    lines = log.splitlines()
    for i, line in enumerate(lines):
        if FAULT.search(line):
            return "\n".join(lines[max(0, i - 3):i + 80])
    return ""


def plugin_of(crash, fault):
    """The plug-in whose code failed: the first stack frame that isn't .NET's or Rhino's,
    else the first .rhp or .gha in Wine's backtrace."""
    for frame in re.findall(r"^\s*at ([\w.`+<>]+)\(", crash, re.M):
        if not NOT_PLUGINS.match(frame):
            return frame.split(".")[0]
    m = re.search(r"\b([\w .-]+?\.(?:rhp|gha))\b", fault.split("Modules:")[0], re.I)
    return m.group(1).strip() if m else ""


def analyse(prefix, log_path, since, exit_status=0):
    crash = crash_file(prefix, since)
    log = read(log_path)
    dump = dump_file(prefix, since)
    fault = "\n".join(x for x in (dump and "Rhino's crash dump: " + dump, fault_output(log)) if x)
    res = {"crashed": bool(crash or fault), "part": "unknown", "sure": False, "plugin": "", "evidence": "",
           "exit_status": exit_status, "crash": crash.strip(), "fault": fault}
    if not res["crashed"]:
        return res
    for text, sure in ((crash, True), (dump, True), (fault.split("Modules:")[0], False)):
        hits = [(m.start(), part, m) for part, rx in RULES for m in [rx.search(text)] if m]
        if hits:
            _, part, m = min(hits, key=lambda h: h[0])
            line = text[text.rfind("\n", 0, m.start()) + 1:].split("\n", 1)[0]
            res.update(part=part, sure=sure, evidence=line.strip()[:200])
            break
    plugin = plugin_of(crash, fault)
    if plugin and res["part"] == "unknown":
        res.update(part="plugin", plugin=plugin, sure=bool(crash), evidence=plugin)
    elif plugin:
        res["plugin"] = plugin
    return res


def redact(text, user=None, host=None):
    """Takes out what identifies the user: names in paths, email addresses, file names."""
    user = getpass.getuser() if user is None else user
    host = socket.gethostname() if host is None else host
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<email>", text)
    ext = r"\.(?:3dm|3dmbak|gh|ghx|dwg|dxf|stp|step|igs|iges|stl|obj|fbx|skp|pdf|rvt)\b"
    text = re.sub(r"[^\\/\"'<>|:*?\r\n]+?(" + ext + ")", r"<file>\1", text, flags=re.I)
    text = re.sub(r"((?:/home/|[\\/]users[\\/]))[^\\/\s\"':]+", r"\1<user>", text, flags=re.I)
    text = re.sub(r"(<user>[\\/](?:Desktop|Documents|Downloads|Pictures|OneDrive)[\\/])[^\r\n\"']*[\\/]", r"\1<folder>/",
                  text, flags=re.I)
    for name, sub in ((user, "<user>"), (host, "<computer>")):
        if name and len(name) > 2 and name.lower() not in ("root", "user", "wine", "rhino", "linux", "localhost"):
            text = re.sub(r"(?<![\w-])%s(?![\w-])" % re.escape(name), sub, text, flags=re.I)
    return text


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
