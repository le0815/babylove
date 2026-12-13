#!/bin/bash
# A7.G: the chain that turns a rigged Tripo HD baby (image_to_model HD v3.1 face_limit 45000 -> texture_model with
# the same image, delight, original_image alignment -> rig_model biped; see assets/3d/source/tripo/results.json)
# into the input of a5m1_rebuild.sh, the same steps boy-v1-tex went through (A3.T4-T7):
#   1 tripo_cleanup.py --mesh-only 1   base plate cut + sole caps + fingertip despike (Tripo texture kept)
#   2 tripo_decimate.py                light decimation to <= 29.9k triangles, hands / feet / face protected
#   3 tripo_process.py                 weights, 78 -> 51 bones, 0.5 m, face -Y  (--sym 1 when the rig is lopsided)
#   4 tripo_fix_weights.py             thumb chain onto the thumb, torso / armpit stretch smoothing
#   5 tripo_clips.py                   wave_arms, grasp, idle_bounce + hand_L_grip / hand_R_grip
# (tripo_fix_sit.py's corrective shape keys are not used: the game GLB has no morph targets.)
# Usage: tripo_prepare.sh <rigged source.glb> <reference thumb.png> <work dir> <name> [smooth iters] [sym 0|1]
# girl-v1-tex: tripo_prepare.sh assets/3d/source/tripo/girl-v1-tex.glb assets/3d/source/tripo/girl-v1-thumb.png \
#              <work> girl-v1-tex 16 1
# Then: TRIPO_POSE_SET=assets/3d/scripts/pose_sets/girl-v1.json a5m1_rebuild.sh <work>/s4_clips.glb <work>/a5 \
#       <meshy raw dir with anim_highchair_idle.glb> assets/3d/build/tripo/girl-v1-tex.glb
#       node assets/3d/scripts/optimize_one.mjs assets/3d/build/tripo/girl-v1-tex.glb \
#            public/assets/3d/char_baby_girl_newborn_tripo_v1.glb
# Face textures (same UVs): tripo_eyes_closed.py / tripo_expressions.py with --face-dz -0.005 --face-dy 0.012
# --prefix girl_v1 (the girl's eyes sit 5 mm lower and 12 mm further back than boy-v1's).
set -euo pipefail
SRC=$(realpath "$1"); REF=$(realpath "$2"); WORK=$3; NAME=$4; SMOOTH=${5:-16}; SYM=${6:-0}
S=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$S/../../.." && pwd)
mkdir -p "$WORK"; WORK=$(realpath "$WORK")
bl() { local script=$1; shift; flock /tmp/babylove-blender.lock flatpak run --filesystem="$REPO" --filesystem="$WORK" \
  --filesystem="$(dirname "$SRC")" --filesystem="$(dirname "$REF")" org.blender.Blender -b --factory-startup \
  -P "$S/$script" -- "$@"; }
step() { echo "== $1 $(date +%T)"; }
step cleanup; bl tripo_cleanup.py --in "$SRC" --ref "$REF" --out "$WORK/s0_clean.glb" --mesh-only 1 > "$WORK/s0_clean.log" 2>&1
step decimate; bl tripo_decimate.py --in "$WORK/s0_clean.glb" --out "$WORK/s1_dec.glb" --target 29900 --factor 1 \
  --bake none --weights 0.99,0.3,0,0.5,0.5 > "$WORK/s1_dec.log" 2>&1
step process; bl tripo_process.py --repo "$REPO" --in "$WORK/s1_dec.glb" --name "$NAME" --smooth-iters "$SMOOTH" \
  --sym "$SYM" > "$WORK/s2_proc.log" 2>&1
cp "$REPO/assets/3d/build/tripo/$NAME.glb" "$WORK/s2_proc.glb"
step weights; bl tripo_fix_weights.py --in "$WORK/s2_proc.glb" --out "$WORK/s3_fixw.glb" > "$WORK/s3_fixw.log" 2>&1
step clips; bl tripo_clips.py --in "$WORK/s3_fixw.glb" --out "$WORK/s4_clips.glb" > "$WORK/s4_clips.log" 2>&1
step done
