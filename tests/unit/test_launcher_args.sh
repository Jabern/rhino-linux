#!/bin/bash
# tools/rhino-linux turns its arguments into the paths Rhino gets: run it with a
# stand-in wine that records Rhino's argv, in a throwaway prefix. Needs no Wine.
#   bash tests/unit/test_launcher_args.sh
set -euo pipefail
export RHINO_CRASH_WINDOW=0
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
P="$T/p"
mkdir -p "$P/drive_c/Program Files/Rhino 9/System" "$P/drive_c/users/me" "$T/bin" "$T/files"
touch "$P/drive_c/Program Files/Rhino 9/System/Rhino.exe" "$P/system.reg" "$P/user.reg"
cat > "$T/bin/wine" <<'STUB'
#!/bin/bash
case "$*" in *Rhino.exe*) printf '%s\n' "$@" > "$ARGLOG";; esac
exit 0
STUB
cp "$T/bin/wine" "$T/bin/wineserver"; chmod +x "$T/bin/"*
touch "$T/files/100%done.3dm" "$T/files/my model.3dm" "$P/drive_c/users/me/in prefix.3dm"

env -u FLATPAK_ID ARGLOG="$T/args" RHINO_PREFIX="$P" WINE="$T/bin/wine" RHINO_WINESERVER="$T/bin/wineserver" \
    XDG_CONFIG_HOME="$T/cfg" XDG_DATA_HOME="$T/data" XDG_CACHE_HOME="$T/cache" \
    timeout 60 "$REPO/tools/rhino-linux" --version 9 \
    "$T/files/100%done.3dm" "file://$T/files/my%20model.3dm" "$P/drive_c/users/me/in prefix.3dm" \
    /nosplash "/runscript=_-Line" "$T/files/missing.3dm" >/dev/null 2>&1

z() { local p="$1"; printf 'Z:%s' "${p//\//\\}"; }
expected="C:\\Program Files\\Rhino 9\\System\\Rhino.exe
$(z "$T/files/100%done.3dm")
$(z "$T/files/my model.3dm")
C:\\users\\me\\in prefix.3dm
/nosplash
/runscript=_-Line
$(z "$T/files/missing.3dm")"
if [ "$(cat "$T/args")" = "$expected" ]; then
    echo "PASS launcher arguments"
else
    echo "FAIL launcher arguments"; diff <(echo "$expected") "$T/args"; exit 1
fi
