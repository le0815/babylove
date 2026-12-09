#!/bin/bash
# A5.M1: rebuilds every Blender clip of boy-v1 from the scripts (IK fixed pole + soft reach, clearance depth
# cap, flip repair, speed limit, smoothed seated wrist targets) and merges them into one GLB:
#   1 tripo_poses.py      base idles          stand / highchair / tub / lie / sleep / bassinet_idle
#   2 tripo_gestures.py   idle variants       *_idle_b/_c/_d (16)
#   3 tripo_reactions.py  additive reactions  react_* (40, incl. react_*_sleep on bassinet_idle, react_kick_L/R*)
#   4 tripo_sleep.py      transitions         fall_asleep, wake_up
#   5 meshy_retarget.py   highchair_idle      from Meshy anim_highchair_idle (6 Hz low-pass, hip lock),
#                                             fingers from the Blender highchair_idle of step 1
# then tripo_gestures_merge.mjs into a copy of the input (idles thinned at TOL_IDLE_DEG = 0.08 deg), and
# quantize_skin.mjs (weights as normalized bytes, UVs as normalized shorts: room for the clips in 1.7 MB).
# Usage: a5m1_rebuild.sh <in boy-v1-tex.glb> <work dir> <meshy raw dir> [out.glb]
# Then: cp <out> assets/3d/build/tripo/boy-v1-tex.glb &&
#       node assets/3d/scripts/optimize_one.mjs assets/3d/build/tripo/boy-v1-tex.glb public/assets/3d/char_baby_boy_newborn_tripo_v1.glb
set -euo pipefail
IN=$1; WORK=$2; MESHY=$3; OUT=${4:-$WORK/boy-v1-tex.glb}
S=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$S/../../.." && pwd)
mkdir -p "$WORK"; cp "$IN" "$WORK/src.glb"
bl() { local script=$1; shift; flock /tmp/babylove-blender.lock flatpak run --filesystem="$REPO" --filesystem="$WORK" \
  --filesystem="$MESHY" org.blender.Blender -b --factory-startup -P "$S/$script" -- "$@"; }
step() { echo "== $1 $(date +%T)"; }
IDLES=stand_idle,highchair_idle,tub_idle,lie_idle,sleep_idle,bassinet_idle
GEST=stand_idle_b,stand_idle_c,stand_idle_d,highchair_idle_b,highchair_idle_c,highchair_idle_d,tub_idle_b,tub_idle_c,lie_idle_b,lie_idle_c,lie_idle_d,sleep_idle_b,sleep_idle_c,bassinet_idle_b,bassinet_idle_c
REACT=react_laugh,react_laugh_seat,react_laugh_tub,react_laugh_lie,react_giggle,react_giggle_seat,react_giggle_tub,react_giggle_lie,react_kick,react_kick_seat,react_kick_stand,react_pet,react_pet_lie,react_soothe,react_soothe_lie,react_refuse,react_refuse_seat,react_refuse_lie,react_cry,react_cry_seat,react_cry_tub,react_cry_lie,react_yawn,react_yawn_lie,react_yawn_sleep,react_wake,react_bottle,react_laugh_sleep,react_giggle_sleep,react_kick_sleep,react_pet_sleep,react_soothe_sleep,react_refuse_sleep,react_cry_sleep,react_kick_L,react_kick_L_seat,react_kick_L_sleep,react_kick_R,react_kick_R_seat,react_kick_R_sleep
TRANS=fall_asleep,wake_up
[ -f "$WORK/s1_poses.glb" ] || { step poses; bl tripo_poses.py --in "$WORK/src.glb" --out "$WORK/s1_poses.glb" --clips $IDLES > "$WORK/s1_poses.log" 2>&1; }
[ -f "$WORK/s2_gest.glb" ] || { step gestures; bl tripo_gestures.py --in "$WORK/src.glb" --out "$WORK/s2_gest.glb" --clips $GEST > "$WORK/s2_gest.log" 2>&1; }
[ -f "$WORK/s3_react.glb" ] || { step reactions; bl tripo_reactions.py --in "$WORK/src.glb" --out "$WORK/s3_react.glb" --clips $REACT > "$WORK/s3_react.log" 2>&1; }
[ -f "$WORK/s4_sleep.glb" ] || { step sleep; bl tripo_sleep.py --in "$WORK/src.glb" --out "$WORK/s4_sleep.glb" --clips $TRANS > "$WORK/s4_sleep.log" 2>&1; }
[ -f "$WORK/s5_meshy.glb" ] || { step meshy; bl meshy_retarget.py --in "$WORK/src.glb" --meshy "$MESHY" \
  --clips "highchair_idle=anim_highchair_idle.glb:seat:loop:lp=6:hiplock=10" --out "$WORK/s5_meshy.glb" > "$WORK/s5_meshy.log" 2>&1; }
step merge
cd "$REPO"
M=assets/3d/scripts/tripo_gestures_merge.mjs
cp "$WORK/src.glb" "$OUT"
node $M "$OUT" "$WORK/s1_poses.glb" "$OUT" $IDLES
node $M "$OUT" "$WORK/s2_gest.glb" "$OUT" $GEST
DELTA=1 NODES=bottle_grip node $M "$OUT" "$WORK/s3_react.glb" "$OUT" $REACT
node $M "$OUT" "$WORK/s4_sleep.glb" "$OUT" $TRANS
FINGERS_FROM="$WORK/s1_poses.glb:highchair_idle" node $M "$OUT" "$WORK/s5_meshy.glb" "$OUT" highchair_idle
WEIGHT_BITS=8 node assets/3d/scripts/quantize_skin.mjs "$OUT" "$OUT"
step done
