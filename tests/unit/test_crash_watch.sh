#!/bin/bash
# tools/rhino-linux with a stand-in wine: a crash writes the report with the right part and
# fallback, a normal exit and a plain non-zero exit don't. Opens no window, needs no Wine.
#   bash tests/unit/test_crash_watch.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
P="$T/p"; mkdir -p "$T/tools" "$T/bin" "$P/drive_c/Program Files/Rhino 9/System" "$P/drive_c/users/me/Desktop" \
    "$P/drive_c/Program Files (x86)/Microsoft/EdgeWebView/Application/1.0"
cp "$REPO"/tools/*.sh "$REPO"/tools/*.py "$REPO"/tools/*.conf "$REPO/tools/rhino-linux" "$T/tools/"
printf 'import json, os, shutil, sys\njson.dump(dict(os.environ), open(os.path.dirname(sys.argv[1]) + "/env.json", "w"))\nshutil.move(sys.argv[1], sys.argv[1] + ".shown")\n' > "$T/tools/rhino-crash-window.py"
touch "$P/drive_c/Program Files/Rhino 9/System/Rhino.exe" "$P/system.reg" "$P/user.reg" \
    "$P/drive_c/Program Files (x86)/Microsoft/EdgeWebView/Application/1.0/msedgewebview2.exe"
cat > "$T/bin/wine" <<'STUB'
#!/bin/bash
case "$*" in *Rhino.exe*) ;; *) exit 0;; esac
[ "$MODE" = crash ] && printf '[ERROR] FATAL UNHANDLED EXCEPTION: System.ArgumentException: WebView2 was already initialized\n' \
    > "$WINEPREFIX/drive_c/users/me/Desktop/RhinoDotNetCrash.txt"
echo "a log line"
[ "$MODE" = crash ] && sleep 6 &
[ "$MODE" = flood ] && { for i in $(seq 20000); do echo "line $i of a lot of output"; done; exit 0; }
[ "$MODE" = normal ] && exit 0
exit 3
STUB
mkdir -p "$T/lib/wine-webview2"; cp "$T/bin/wine" "$T/lib/wine-webview2/wv2host"
cp "$T/bin/wine" "$T/bin/wineserver"; chmod +x "$T/bin/"* "$T/lib/wine-webview2/wv2host"
run() {
    rm -f "$T"/state/rhino-linux/crash-*
    local status=0 webview="${2:-}"; [ "$webview" = closed ] && webview=""
    env -u FLATPAK_ID -u RHINO_CRASH_WINDOW MODE="$1" RHINO_PREFIX="$P" WINE="$T/bin/wine" RHINO_WINESERVER="$T/bin/wineserver" \
        RHINO_WEBVIEW="$webview" XDG_CONFIG_HOME="$T/cfg" XDG_DATA_HOME="$T/data" XDG_CACHE_HOME="$T/cache" XDG_STATE_HOME="$T/state" \
        timeout 60 bash -c '[ "$1" = closed ] && exec >&-; exec "$2" --version 9' - "${2:-}" "$T/tools/rhino-linux" > "$T/out" 2>&1 || status=$?
    echo "$status"
}
check() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: got '$2', want '$3'"; cat "$T/out"; exit 1; fi; }
field() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["part"], (d["fallback"] or {}).get("env"))' "$(shown)"; }
opened() { compgen -G "$T/state/rhino-linux/crash-*" >/dev/null && echo yes || echo no; }
shown() { for _ in $(seq 20); do compgen -G "$T/state/rhino-linux/crash-*.shown" && return; sleep 0.5; done; }
check "normal exit status" "$(run normal)" 0;  check "normal exit: no window" "$(opened)" no
grep -q "a log line" "$T/out" || { echo "FAIL Rhino's output is passed on"; exit 1; }
check "non-zero exit status" "$(run fail)" 3;  check "non-zero exit: no window" "$(opened)" no
check "crash exit status" "$(run crash)" 3;    check "crash: part and fallback" "$(field)" "webview {'RHINO_WEBVIEW': 'edge'}"
check "restart gets the environment from before the launcher" \
    "$(python3 -c 'import json,sys; e=json.load(open(sys.argv[1])); print([k for k in ("WINEDLLOVERRIDES","RHINO_START_ENV","RHINO_BROKER_CHILD","WINEDLLPATH") if k in e])' "$T/state/rhino-linux/env.json")" "[]"
start=$(date +%s%N); run crash >/dev/null
check "no wait for helpers holding the output" "$([ $(( ($(date +%s%N) - start) / 1000000 )) -lt 2500 ] && echo yes || echo no)" yes
check "started by a relative path" "$(cd "$T"; RHINO_PREFIX="$P" MODE=normal WINE="$T/bin/wine" RHINO_WINESERVER="$T/bin/wineserver" \
    XDG_CONFIG_HOME="$T/cfg" XDG_DATA_HOME="$T/data" XDG_CACHE_HOME="$T/cache" XDG_STATE_HOME="$T/state" \
    timeout 60 tools/rhino-linux --version 9 2>/dev/null | grep -c "a log line")" 1
check "closed output doesn't block Rhino" "$(run flood closed)" 0
rm -f "$P/drive_c/users/me/Desktop/RhinoDotNetCrash.txt"
run crash edge >/dev/null;                     check "Edge in use already: no fallback" "$(field)" "webview None"
