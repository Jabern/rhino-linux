#!/bin/bash
# Runs the Rhino WebView2 suite for Rhino 8 and 9, each with WebView2-Linux (native)
# and Microsoft's Edge WebView2, one Rhino at a time.
#   run_all.sh R8_PREFIX R9_PREFIX [WINE] [MODES]     MODES default: "native edge"
here="$(cd "$(dirname "$0")" && pwd)"
r8="${1:?usage: run_all.sh R8_PREFIX R9_PREFIX [WINE] [MODES]}"; r9="${2:?}"; wine="${3:-}"
modes="${4:-native edge}"
out="${WV2_OUT:-$here/out}"
status=0
for v in 8 9; do
    prefix=$r8; [ $v = 9 ] && prefix=$r9
    for m in $modes; do
        "$here/run.py" --version $v --mode $m --prefix "$prefix" ${wine:+--wine "$wine"} --out "$out" || status=1
        echo
    done
done
exit $status
