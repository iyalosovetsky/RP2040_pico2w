#!/usr/bin/env bash
# Builds the bridge's own logic as a program for this PC (host/host_main.c says what that
# covers): host/build/bridge_host <serial port> [http port]
#
#   host/build.sh
#   python3 host/fake_board.py &                 # prints a port, e.g. /dev/pts/7 - or use the real board's
#   host/build/bridge_host /dev/pts/7 8768       # then open http://127.0.0.1:8768/
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
OUT="$HERE/build"
VIEWER="$ROOT/../cad/viewer"
mkdir -p "$OUT/gen"

python3 "$ROOT/tools/pack_parts.py" "$VIEWER/parts.js" "$OUT/gen/parts.js"
python3 "$ROOT/tools/gen_web_files.py" "$OUT/gen" \
    "/,/index.html=$VIEWER/roboruka.html" \
    "/parts.js=$OUT/gen/parts.js" \
    "/vendor/three.min.js=$VIEWER/vendor/three.min.js" \
    "/vendor/OrbitControls.js=$VIEWER/vendor/OrbitControls.js" \
    "/wifi=$ROOT/web/wifi.html" \
    "/rig=$ROOT/web/rig.html"

cc -O1 -g -Wall -Wextra -D_GNU_SOURCE -pthread \
    -I "$HERE" -I "$ROOT/src" \
    "$HERE/host_main.c" "$ROOT/src/api_handlers.c" "$ROOT/src/grbl_link.c" "$ROOT/src/shared_state.c" \
    "$OUT/gen/web_files.c" "$OUT/gen/web_files.S" \
    -o "$OUT/bridge_host"
echo "Built: $OUT/bridge_host"
