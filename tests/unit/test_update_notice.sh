#!/bin/bash
# tools/rhino-linux in the Flatpak: a notification when the installed Wine runtime isn't
# the one the app comes with, and none otherwise. Rhino starts either way. Needs no Wine.
#   bash tests/unit/test_update_notice.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
P="$T/p"; R="$T/data/wine-rhino"
mkdir -p "$P/drive_c/Program Files/Rhino 9/System" "$P/drive_c/users/me" "$R/bin" "$T/bin"
touch "$P/drive_c/Program Files/Rhino 9/System/Rhino.exe" "$P/system.reg" "$P/user.reg"
printf '#!/bin/bash\ncase "$*" in *Rhino.exe*) touch "%s";; esac\n' "$T/started" > "$R/bin/wine"
cp "$R/bin/wine" "$R/bin/wineserver"
printf '#!/bin/bash\nprintf "%%s\\n" "$@" > "%s"\n' "$T/notice" > "$T/bin/gdbus"
chmod +x "$R/bin/"* "$T/bin/"*
current="$(sed -n 's/^WINE_RELEASE_SHA256="\([0-9a-f]*\)".*/\1/p' "$REPO/install.sh")"
[ -n "$current" ]

fail=0
check() { # what stamp notice(yes/no) [VAR=value]
    local got=no
    rm -f "$T/notice" "$T/started" "$R/.rhino-linux-runtime"
    [ -z "$2" ] || echo "$2" > "$R/.rhino-linux-runtime"
    env ${FP-FLATPAK_ID=test} ${4:-X=} RHINO_BROKER_CHILD=1 RHINO_CRASH_WINDOW=0 RHINO_PREFIX="$P" PATH="$T/bin:$PATH" \
        XDG_CONFIG_HOME="$T/cfg" XDG_DATA_HOME="$T/data" XDG_CACHE_HOME="$T/cache" \
        timeout 60 "$REPO/tools/rhino-linux" --version 9 >"$T/out" 2>&1 || true
    [ ! -e "$T/notice" ] || got=yes
    if [ "$got" = "$3" ] && [ -e "$T/started" ]; then echo "PASS $1"
    else echo "FAIL $1: notice $got, started $([ -e "$T/started" ] && echo yes || echo no)"; tail -5 "$T/out"; fail=1; fi
}
check "old runtime: notice" 0123abcd yes
check "current runtime: none" "$current" no
check "runtime built here: none" local-build no
check "no stamp: none" "" no
check "asked in the app: none" 0123abcd no RHINO_UPDATE_NOTICE=0
FP="-u FLATPAK_ID" check "not the Flatpak: none" 0123abcd no
exit $fail
