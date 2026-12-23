#!/bin/bash
# Build blood-audio into build/. With arguments, pass them to blood: tools/build.sh test, tools/build.sh check, tools/build.sh lint.
# BLOOD_ENV may name a shell file that puts blood, BLOOD_CC and BLOOD_WASM_LD in the environment.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -n ${BLOOD_ENV:-} ]] && . "$BLOOD_ENV"
command -v blood >/dev/null || { echo "blood is not on PATH. Install it, or set BLOOD_ENV to a file that sets it up." >&2; exit 1; }
# The compiler can use a lot of memory, so cap it where systemd is around.
cap=()
if systemd-run --user --scope -q true 2>/dev/null; then
  cap=(systemd-run --user --scope -q -p "MemoryMax=${BLOOD_MEMORY:-6G}" -p MemorySwapMax=0 nice)
fi
blood pkg fetch >/dev/null
if (( $# )); then exec "${cap[@]}" blood "$@"; fi
mkdir -p build
# A running program cannot be overwritten, so an MCP server that is still open keeps the old one.
"${cap[@]}" blood build blood_audio.main -o build/blood-audio.new
mv -f build/blood-audio.new build/blood-audio
