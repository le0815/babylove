# A5.M1 — Sửa dữ liệu chuyển động (báo cáo ART)

Ngày 2026-12-09. Phạm vi: chỉ `assets/` và `docs/ART_3D.md`. Không sửa `src/`, `tests/`, `scripts/`. Chưa commit.

## Tóm tắt
- GLB chính `/root/babylove/public/assets/3d/char_baby_boy_newborn_tripo_v1.glb`: **1 682 384 B** (trước 1 692 496 B, ngân sách 1 700 000 B), meshopt, không Draco. `npm test`: 36 file, 218 test đều qua.
- Số clip: 53 → 66. Thêm 13 clip mới, không đổi tên hay bỏ clip nào.
- Đạt tiêu chí, đo thô (tay ≤ 400 °/s, đầu ≤ 250 °/s, idle/sleep ≤ 120 °/s, seam ≤ 1°): **15/53 → 65/66**. Còn trượt: `lie_idle_d` (139 °/s).
- Không còn lật tay do IK. Đỉnh tốc độ tay ở phản ứng giảm từ 2 900–5 200 °/s xuống ≤ 399 °/s.

## Nguyên nhân gốc
1. **`GCtx.clearance` sai dấu** (tripo_gestures.py). Khi tay ở cạnh hông, hàm báo "bên trong" (−143 mm), nên bước đẩy tay ra hất cánh tay 98° trong một khung (`react_laugh*`, `react_giggle*`).
   - Sửa: chỉ coi là "trong" khi điểm nằm phía âm của pháp tuyến **và** cách mặt dưới `DEEP` (12 mm).
2. **Pole IK lấy theo độ lệch khuỷu.** Với tay gần thẳng, độ lệch gần 0, nên khuỷu nhảy sang phía kia, xoay tới 165° trong một khung. Gặp ở `react_yawn_lie`, `react_refuse_lie`, `react_wake`, `wake_up`, `fall_asleep`, `lie_idle_c/_d`.
   - Sửa: `hinge_pole`, cố định phía khuỷu theo trục bản lề của tư thế gốc.
3. **Kẹp tầm với cứng** làm khuỷu rất nhạy khi tay gần duỗi thẳng, gây giật cẳng tay 22° ở `highchair_idle_b/_c/_d`.
   - Sửa: `soft_reach` (kẹp mềm bằng tanh), cộng làm mượt quỹ đạo cổ tay.
4. **Đích tay đi đường thẳng sát vai**, nên hướng IK quay vòng quanh vai.
   - Sửa: `sph_lerp`, nội suy hướng quanh vai và nội suy khoảng cách.
5. **Idle giật bậc** do bước tỉa key khi merge (sai số 0,3°).
   - Sửa: idle giữ sai số 0,08°.

## Thay đổi theo script (tái lập được)
| Script | Thay đổi |
|---|---|
| `assets/3d/scripts/tripo_poses.py` | `soft_reach`, `hinge_pole`, `sph_lerp`, `flip_repair`, `speed_limit`. Trần tốc độ: tay 360 °/s, đầu 210 °/s, mọi idle kể cả `_b/_c/_d` 108 °/s. Thêm `smooth_track` cho `highchair_idle`, `tub_idle`. |
| `assets/3d/scripts/tripo_gestures.py` | Sửa `clearance`. `ik_arm` dùng `soft_reach` + `hinge_pole`. Đích neo tay nội suy bằng `sph_lerp`. Chạy `flip_repair` + `speed_limit` sau khi bake. |
| `assets/3d/scripts/tripo_reactions.py` | 7 clip `react_<key>_sleep` trên `bassinet_idle`. Làm lại `react_yawn_sleep` trên `bassinet_idle`. Thêm `react_kick_L/_R` (+ `_seat`, `_sleep`). |
| `assets/3d/scripts/tripo_sleep.py` | Log thêm `flip_repairs` và `speed_limit`. |
| `assets/3d/scripts/meshy_retarget.py` | Tuỳ chọn `lp=<Hz>` (lọc thông thấp) và `hiplock=<°>` (khoá trôi hông). |
| `assets/3d/scripts/tripo_gestures_merge.mjs` | `TOL_IDLE_DEG` (mặc định 0,08°). `FINGERS_FROM` để thay kênh ngón tay. |
| `assets/3d/scripts/quantize_skin.mjs` (mới) | Trọng số skin lưu uint8 chuẩn hoá, UV lưu uint16 chuẩn hoá (chuẩn glTF lõi). |
| `assets/3d/scripts/optimize_one.mjs` (mới) | Tối ưu (meshopt) một file. |
| `assets/3d/scripts/a5m1_rebuild.sh` (mới) | Dựng lại toàn bộ theo thứ tự: poses → gestures → reactions → sleep → Meshy → merge → quantize. Mất khoảng 2,3 giờ. |

Lệnh dựng lại:
```sh
bash assets/3d/scripts/a5m1_rebuild.sh <boy-v1-tex.glb gốc> <thư mục làm việc> <thư mục chứa anim_highchair_idle.glb>
cp <thư mục làm việc>/boy-v1-tex.glb assets/3d/build/tripo/boy-v1-tex.glb
node assets/3d/scripts/optimize_one.mjs assets/3d/build/tripo/boy-v1-tex.glb public/assets/3d/char_baby_boy_newborn_tripo_v1.glb
```
Bản gốc trước khi sửa: `/root/babylove/assets/previews/3d/motion-fix-A5M1/_work/src.glb` và `_work/pub_before.glb`.

**Việc cho DEV (T5.M2):**
- Các clip `_sleep` mới sẽ được `reactionClips` chọn tự động.
- `kickSuffixes` của nôi cần trỏ sang `_sleep`.
- Cần thêm phần chọn `react_kick_L/_R` theo chân được chạm.

## Số liệu trước/sau
- Cách đo: three.js AnimationMixer, 60 fps. Phản ứng additive đo trên nền của nó ở trọng số 1.
- Giá trị trong bảng là đỉnh tốc độ góc (°/s), theo thứ tự tay/đầu/toàn thân.
- Cột "sanitizer" là giá trị sau `sanitizeAnimationClip`.

| Clip | Trước thô | Trước sanitizer | Trước | Sau thô | Sau sanitizer | Seam ° | Sau |
|---|---|---|---|---|---|---|---|
| `idle_bounce` | 4/3/8 | 4/3/8 | đạt | 4/3/8 | 4/3/8 | 0.03 | đạt |
| `grasp` | 254/0/254 | 254/0/254 | đạt | 254/0/254 | 254/0/254 |  | đạt |
| `wave_arms` | 321/0/321 | 321/0/321 | đạt | 321/0/321 | 321/0/321 |  | đạt |
| `stand_idle` | 29/49/49 | 29/49/49 | đạt | 29/41/41 | 29/41/41 | 0.49 | đạt |
| `tub_idle` | 183/46/183 | 183/46/183 | **trượt** | 41/55/55 | 41/55/55 | 0.4 | đạt |
| `lie_idle` | 56/45/56 | 56/45/56 | đạt | 12/32/32 | 12/32/32 | 0.35 | đạt |
| `sleep_idle` | 47/2/53 | 47/2/53 | đạt | 11/2/53 | 11/2/53 | 0.88 | đạt |
| `bassinet_idle` | 267/54/267 | 267/54/267 | **trượt** | 28/53/53 | 28/53/53 | 0.89 | đạt |
| `stand_idle_b` | 88/40/88 | 88/40/88 | đạt | 88/61/88 | 88/61/88 | 0 | đạt |
| `stand_idle_c` | 350/43/350 | 350/43/350 | **trượt** | 118/50/118 | 118/50/118 | 0 | đạt |
| `stand_idle_d` | 89/60/89 | 89/60/89 | đạt | 83/28/83 | 83/28/83 | 0.35 | đạt |
| `highchair_idle` | 671/50/671 | 340/50/340 | **trượt** | 100/51/100 | 100/51/100 | 0.51 | đạt |
| `highchair_idle_b` | 671/59/671 | 340/59/340 | **trượt** | 118/32/118 | 118/32/118 | 0.69 | đạt |
| `highchair_idle_c` | 667/50/667 | 337/50/337 | **trượt** | 87/37/87 | 87/37/87 | 0.69 | đạt |
| `highchair_idle_d` | 665/61/665 | 336/61/336 | **trượt** | 82/46/82 | 82/46/82 | 0.69 | đạt |
| `tub_idle_b` | 248/52/248 | 248/52/248 | **trượt** | 116/46/116 | 116/46/116 | 0.4 | đạt |
| `tub_idle_c` | 194/60/194 | 194/60/194 | **trượt** | 68/26/68 | 68/26/68 | 0.4 | đạt |
| `lie_idle_b` | 279/69/279 | 279/69/279 | **trượt** | 116/49/116 | 116/49/116 | 0.25 | đạt |
| `lie_idle_c` | 951/57/951 | 340/57/340 | **trượt** | 107/41/107 | 107/41/107 | 0.25 | đạt |
| `lie_idle_d` | 3217/43/3217 | 468/43/468 | **trượt** | 139/47/139 | 139/47/139 | 0.35 | **trượt** |
| `sleep_idle_b` | 94/30/94 | 94/30/94 | đạt | 90/30/90 | 90/30/90 | 0.88 | đạt |
| `sleep_idle_c` | 134/26/134 | 134/26/134 | **trượt** | 104/30/104 | 104/30/104 | 0.88 | đạt |
| `bassinet_idle_b` | 377/62/377 | 267/62/267 | **trượt** | 109/55/109 | 109/55/109 | 0 | đạt |
| `bassinet_idle_c` | 270/49/270 | 270/49/270 | **trượt** | 103/55/103 | 103/55/103 | 0.63 | đạt |
| `react_laugh` | 2947/98/2947 | 452/98/452 | **trượt** | 363/100/363 | 363/100/363 |  | đạt |
| `react_laugh_seat` | 2034/98/2034 | 366/98/366 | **trượt** | 357/98/357 | 357/98/357 |  | đạt |
| `react_laugh_tub` | 2366/102/2366 | 361/102/361 | **trượt** | 348/102/348 | 348/102/348 |  | đạt |
| `react_laugh_lie` | 4064/60/4064 | 710/60/710 | **trượt** | 399/48/399 | 378/48/378 |  | đạt |
| `react_giggle` | 2938/158/2938 | 371/158/371 | **trượt** | 361/159/361 | 361/159/361 |  | đạt |
| `react_giggle_seat` | 1603/157/1603 | 348/157/348 | **trượt** | 357/152/357 | 357/152/357 |  | đạt |
| `react_giggle_tub` | 2248/156/2248 | 353/156/353 | **trượt** | 350/156/350 | 350/156/350 |  | đạt |
| `react_giggle_lie` | 3438/155/3438 | 465/155/465 | **trượt** | 361/155/361 | 361/155/361 |  | đạt |
| `react_kick` | 67/43/826 | 67/43/356 | đạt | 67/32/825 | 67/32/355 |  | đạt |
| `react_kick_seat` | 643/71/730 | 325/71/353 | **trượt** | 68/54/731 | 68/54/356 |  | đạt |
| `react_kick_stand` | 436/71/803 | 354/71/384 | **trượt** | 354/73/803 | 354/73/384 |  | đạt |
| `react_pet` | 29/39/39 | 29/39/39 | đạt | 29/51/51 | 29/51/51 | 0.04 | đạt |
| `react_pet_lie` | 33/54/54 | 33/54/54 | đạt | 33/47/47 | 33/47/47 | 0.38 | đạt |
| `react_soothe` | 53/59/59 | 53/59/59 | đạt | 54/69/69 | 54/69/69 |  | đạt |
| `react_soothe_lie` | 59/43/59 | 59/43/59 | đạt | 59/39/59 | 59/39/59 |  | đạt |
| `react_refuse` | 2934/392/2934 | 352/369/369 | **trượt** | 362/227/362 | 362/227/362 |  | đạt |
| `react_refuse_seat` | 863/392/863 | 349/358/358 | **trượt** | 350/218/350 | 350/218/350 |  | đạt |
| `react_refuse_lie` | 5193/376/5193 | 417/370/417 | **trượt** | 360/241/360 | 360/241/360 |  | đạt |
| `react_cry` | 337/59/337 | 337/59/337 | đạt | 361/68/361 | 361/68/361 | 0.58 | đạt |
| `react_cry_seat` | 643/66/643 | 324/66/324 | **trượt** | 128/53/140 | 128/53/140 | 0.37 | đạt |
| `react_cry_tub` | 621/51/621 | 353/51/353 | **trượt** | 354/51/354 | 354/51/354 | 0.89 | đạt |
| `react_cry_lie` | 1745/63/1745 | 341/63/341 | **trượt** | 353/51/353 | 353/51/353 | 0.89 | đạt |
| `react_yawn` | 821/64/821 | 360/64/360 | **trượt** | 261/64/261 | 261/64/261 |  | đạt |
| `react_yawn_lie` | 4575/51/4575 | 438/51/438 | **trượt** | 245/52/245 | 245/52/245 |  | đạt |
| `react_yawn_sleep` | 4604/49/4604 | 433/49/433 | **trượt** | 178/48/178 | 178/48/178 |  | đạt |
| `react_wake` | 4450/177/4450 | 522/177/522 | **trượt** | 358/177/358 | 358/177/358 |  | đạt |
| `react_bottle` | 644/53/644 | 326/53/326 | **trượt** | 269/57/269 | 269/57/269 | 0.79 | đạt |
| `react_laugh_sleep` | – | – | – | 243/40/306 | 243/40/306 |  | đạt |
| `react_giggle_sleep` | – | – | – | 211/146/211 | 211/146/211 |  | đạt |
| `react_kick_sleep` | – | – | – | 67/36/825 | 67/36/354 |  | đạt |
| `react_pet_sleep` | – | – | – | 34/41/53 | 34/41/53 | 0.4 | đạt |
| `react_soothe_sleep` | – | – | – | 58/44/58 | 58/44/58 |  | đạt |
| `react_refuse_sleep` | – | – | – | 361/239/361 | 361/239/361 |  | đạt |
| `react_cry_sleep` | – | – | – | 314/37/314 | 314/37/314 | 0.73 | đạt |
| `react_kick_L` | – | – | – | 61/32/825 | 61/32/344 |  | đạt |
| `react_kick_L_seat` | – | – | – | 61/54/730 | 61/54/356 |  | đạt |
| `react_kick_L_sleep` | – | – | – | 61/36/825 | 61/36/344 |  | đạt |
| `react_kick_R` | – | – | – | 61/32/823 | 61/32/345 |  | đạt |
| `react_kick_R_seat` | – | – | – | 61/54/730 | 61/54/356 |  | đạt |
| `react_kick_R_sleep` | – | – | – | 61/36/822 | 61/36/345 |  | đạt |
| `fall_asleep` | 1694/57/1694 | 360/57/360 | **trượt** | 287/57/287 | 287/57/287 |  | đạt |
| `wake_up` | 3615/67/3615 | 451/67/451 | **trượt** | 357/67/357 | 357/67/357 |  | đạt |

Với các clip kick, cột "toàn thân" là tốc độ của chân. Tiêu chí của brief chỉ áp cho tay và đầu, nên các clip kick vẫn tính là đạt.

## Hình ảnh
Tất cả nằm trong `/root/babylove/assets/previews/3d/motion-fix-A5M1/`:
- `sheets/*.jpg`: 44 sheet, mỗi sheet 7 góc × 8 thời điểm.
- `videos/*.mp4`: 44 video quay vòng.
- `closeups/`: cận cảnh 3× (`react_laugh_lie_top`, `react_giggle_lie_34top`, `highchair_idle_34top`, `react_giggle_sleep_top`, `orbit_laugh_lie_strip`).
- `scripts/`: `measure.ts`, `bake.ts`, `render_review.py`, `jobs.txt`, `keysteps.mjs`.
- `data/`: `before.json`, `after.json`.

Đã xem từng sheet. Không còn khung nào tay xoay ngược hay khuỷu nhảy phía.

## Còn tồn tại
1. **`lie_idle_d` 139 °/s** (tay trái). Làm mượt không hội tụ: chạy hết 400 vòng mà vẫn trượt, tư thế bị đổi tới 39°. Cần dựng lại cử chỉ.
2. **Cử chỉ trong idle biến thể chậm và mềm hơn bản cũ.** Tư thế bị đổi tới 22,7° ở `bassinet_idle_b`.
3. **Xuyên nhẹ:**
   - `react_giggle_lie`: −0,32 mm.
   - `react_wake`: −0,72 mm.
   - Ở cận cảnh, tay áo hơi bóp ở vai khi giơ tay cao (lỗi skin).
4. **Meshy `highchair_idle`:**
   - Cẳng tay xuyên khay −2,9 mm.
   - Tư thế khác với `_b/_c/_d` (vẫn là bản Blender).
5. **Kick:**
   - Chân vẫn nhanh: 730–825 °/s thô.
   - Chưa có `react_kick_L/_R` cho tư thế đứng.
6. **Đầu ở `react_refuse*`** 218–241 °/s: đạt nhưng sát trần 250.
7. **Trọng số skin 8 bit:** đây là thay đổi dữ liệu mesh để vừa ngân sách, cần LEAD duyệt.
8. **Một số góc render bị đồ vật che.** Ở ghế ăn, bàn thay tã và nôi, góc back và 34_low (và front ở nôi) bị che.
9. **Chưa kiểm trong game:** chưa chạy `npm run build` hay Playwright, chưa chụp màn hình trong game.
