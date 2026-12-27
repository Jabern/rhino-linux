#!/bin/bash
# tools/rhino-linux puts Rhino 7's Help sites in the "restricted" zone once (see the
# comment there): run it with a stand-in wine that records its calls. Needs no Wine.
#   bash tests/unit/test_help_zone.sh
set -euo pipefail
export RHINO_CRASH_WINDOW=0
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
P="$T/p"
mkdir -p "$P/drive_c/users/me" "$T/bin"
for v in 7 9; do
    mkdir -p "$P/drive_c/Program Files/Rhino $v/System"
    touch "$P/drive_c/Program Files/Rhino $v/System/Rhino.exe"
done
touch "$P/system.reg" "$P/user.reg"
printf '#!/bin/bash\n[[ "$*" != *ZoneMap* ]] || printf "%%s\\n" "$*" >> "$ZONELOG"\n' > "$T/bin/wine"
printf '#!/bin/bash\n' > "$T/bin/wineserver"; chmod +x "$T/bin/"*

start() {
    : > "$T/log"
    env -u FLATPAK_ID ZONELOG="$T/log" RHINO_PREFIX="$P" WINE="$T/bin/wine" RHINO_WINESERVER="$T/bin/wineserver" \
        XDG_CONFIG_HOME="$T/cfg" XDG_DATA_HOME="$T/data" XDG_CACHE_HOME="$T/cache" \
        timeout 60 "$REPO/tools/rhino-linux" --version "$1" >/dev/null 2>&1 || true
}
check() { if [ "$(cat "$T/log")" = "$2" ]; then echo "PASS $1"; else echo "FAIL $1"; cat "$T/log"; exit 1; fi; }

Z='Software\Microsoft\Windows\CurrentVersion\Internet Settings\ZoneMap\Domains'
www="reg add HKCU\\$Z\\rhino3d.com\\www /v https /t REG_DWORD /d 4 /f"
docs="reg add HKCU\\$Z\\mcneel.com\\docs /v https /t REG_DWORD /d 4 /f"
start 9; check "Rhino 9: no zones" ""
start 7; check "Rhino 7: both Help sites" "$www
$docs"
# as Wine writes it; a zone chosen by hand stays
printf '[%s] 1795883764\n"https"=dword:00000002\n' "${Z//\\/\\\\}\\\\rhino3d.com\\\\www" > "$P/user.reg"
start 7; check "a site that has a zone keeps it" "$docs"
printf '[%s] 1795883764\n"https"=dword:00000004\n' "${Z//\\/\\\\}\\\\mcneel.com\\\\docs" >> "$P/user.reg"
start 7; check "set once" ""
