#!/bin/bash
# Renders every job in jobs.txt sequentially (Blender via flock), then assembles sheet/video/strip per clip.
OUT=/root/babylove/assets/previews/3d/motion-review-3/art
assemble() { # $1 group dir  $2 frame dir name
  fd="$OUT/render/$1/frames/$2"; base="$1__$2"
  [ -f "$fd/s_055.png" ] || { echo "MISSING $fd"; return; }
  ffmpeg -nostdin -y -loglevel error -start_number 0 -i "$fd/s_%03d.png" -vf tile=8x7 "$OUT/sheets/$base.png"
  ffmpeg -nostdin -y -loglevel error -framerate 15 -start_number 0 -i "$fd/o_%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 26 "$OUT/videos/$base.mp4"
  n=$(ls "$fd" | grep -c '^o_'); step=$(( (n + 15) / 16 ))
  ffmpeg -nostdin -y -loglevel error -start_number 0 -i "$fd/o_%04d.png" -vf "select='not(mod(n\,$step))',scale=160:160,tile=8x2" -frames:v 1 "$OUT/strips/$base.png"
  rm -rf "$fd"
}
while read -r g pose items; do
  [ -z "$g" ] && continue
  todo=""
  for it in ${items//,/ }; do name=${it%%:*}; d=${name//@/_at_}
    if [ -f "$OUT/sheets/${g}__$d.png" ]; then continue; fi
    if [ -f "$OUT/render/$g/frames/$d/s_055.png" ] && [ -f "$OUT/render/$g/frames/$d/o_0001.png" ] && [ "$g" != "" ] && [ -n "$(ls $OUT/render/$g/frames/$d | tail -1)" ] && [ "$REUSE" = "1" ]; then assemble "$g" "$d"; continue; fi
    todo="$todo,$it"; done
  todo=${todo#,}
  [ -z "$todo" ] && continue
  echo "GROUP $g $pose $(date +%T)"
  flock /tmp/babylove-blender.lock flatpak run --filesystem=/root/babylove org.blender.Blender -b --factory-startup -P $OUT/scripts/render_review.py -- --bake $OUT/_tmp/bake_$g.glb --rooms /root/babylove/assets/3d/build --out $OUT/render/$g --items "$todo" --times 8 --orbit 1 --ostep 2 --res 200 < /dev/null 2>&1 | grep -E "DONE|Error|Traceback"
  for it in ${todo//,/ }; do name=${it%%:*}; assemble "$g" "${name//@/_at_}"; done
done < $OUT/scripts/jobs.txt
echo ALL_DONE $(date +%T)
