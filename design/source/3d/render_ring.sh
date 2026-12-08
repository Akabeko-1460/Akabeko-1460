#!/usr/bin/env bash
# Renders the rotating ring loop (cover). Usage: bash render_ring.sh desktop|mobile [frames]
set -euo pipefail
B=${BLENDER:-blender}
HERE=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
kind=${1:-desktop}; N=${2:-160}
OUT="$HERE/renders/ring/$kind"; mkdir -p "$OUT"
common=(--look ring --hdri studio_small_09 --hdri-strength 1.3 --frames "$N")
for k in $(seq 0 $((N - 1))); do
  f=$(printf "%03d" "$k")
  [[ -f "$OUT/f$f.png" ]] && continue
  if [[ $kind == desktop ]]; then
    "$B" -b --factory-startup -P "$HERE/crimson_motion.py" -- "${common[@]}" --frame "$k" --res 1200x520 --samples 48 --shift-x -0.22 --scale 0.86 --out "$OUT/f$f.png" > /dev/null 2>&1
  else
    "$B" -b --factory-startup -P "$HERE/crimson_motion.py" -- "${common[@]}" --frame "$k" --res 600x800 --samples 48 --shift-x 0 --shift-y 0.0 --lens 58 --scale 0.8 --out "$OUT/f$f.png" > /dev/null 2>&1
  fi
done
echo "done $kind"
