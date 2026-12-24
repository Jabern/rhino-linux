#!/bin/bash
# A WINEPREFIX (or WINEARCH, WINESERVER, ...) exported in the user's profile is another
# program's: Rhino must not be started, set up or repaired there. Needs no Wine.
#   bash tests/unit/test_wine_env.sh
set -euo pipefail
export RHINO_CRASH_WINDOW=0
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
rhino_in() { mkdir -p "$1/drive_c/Program Files/$2/System" "$1/drive_c/users/me"; touch "$1/drive_c/Program Files/$2/System/Rhino.exe" "$1/system.reg" "$1/user.reg"; }
mkdir -p "$T/bin" "$T/cfg/rhino-linux" "$T/other"
cat > "$T/bin/wine" <<'STUB'
#!/bin/bash
echo "${WINEPREFIX:-none} arch=${WINEARCH:-} server=${WINESERVER:-}" >> "$ENVLOG"
exit 0
STUB
cp "$T/bin/wine" "$T/bin/wineserver"; chmod +x "$T/bin/"*
run() {   # run SCRIPT ARGS... with the profile's Wine settings
    : > "$T/env"
    env -u FLATPAK_ID -u RHINO_PREFIX HOME="$T/home" ENVLOG="$T/env" WINE="$T/bin/wine" RHINO_WINESERVER="$T/bin/wineserver" \
        WINEPREFIX="$T/other" WINEARCH=win32 WINESERVER=/nonexistent XDG_CONFIG_HOME="$T/cfg" XDG_DATA_HOME="$T/data" \
        XDG_CACHE_HOME="$T/cache" timeout 60 "$@" > "$T/out" 2>&1 || true
}
fail=0
check() {   # check NAME PREFIX: every Wine call used PREFIX and none of the profile's settings
    if [ -s "$T/env" ] && ! grep -vE "^$2 arch=(win64)? server=(/.*/bin/wineserver)?\$" "$T/env"; then echo "PASS $1"
    else echo "FAIL $1"; sort -u "$T/env"; tail -5 "$T/out"; fail=1; fi
}
rhino_in "$T/home/.wine-rhino9" "Rhino 9"
run "$REPO/tools/rhino-linux" --version 9; check "launch ignores the profile's WINEPREFIX" "$T/home/.wine-rhino9"
run "$REPO/tools/rhino-linux"; check "launch without a version too" "$T/home/.wine-rhino9"
run "$REPO/tools/deploy-rhino.sh" --version 9 --wine "$T/bin/wine" --skip-desktop
if grep -qxF "Prefix: $T/home/.wine-rhino9" "$T/out"; then echo "PASS setup ignores it"; else echo "FAIL setup ignores it"; head -20 "$T/out"; fail=1; fi
check "setup's Wine calls" "$T/home/.wine-rhino9"
[ -z "$(ls -A "$T/other")" ] && echo "PASS the other prefix is untouched" || { echo "FAIL the other prefix was written to"; fail=1; }
RHINO_PREFIX= ; rm -rf "$T/home/.wine-rhino9" "$T/cfg"; rhino_in "$T/other" "Rhino 7"
run "$REPO/tools/rhino-linux"; check "a Rhino installed there before, and no other, still opens" "$T/other"
run "$REPO/tools/rhino-linux" --version 7; check "the same with its version" "$T/other"
exit $fail
