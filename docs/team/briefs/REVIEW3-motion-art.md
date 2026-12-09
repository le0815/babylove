# ART — Review hoạt ảnh lần 3 (offline, Blender, góc 3D)

Thư mục output: `assets/previews/3d/motion-review-3/art/`

## Bối cảnh

Chủ dự án chơi thử và báo: **hoạt ảnh của bé chưa tốt, bị sai hướng và giật (choppy)**. Yêu cầu review TOÀN BỘ hoạt ảnh. **Bắt buộc xem bằng góc nhìn 3D**: quay camera quanh bé (trước, sau, trái, phải, 3/4 trên, 3/4 dưới, trên xuống) trong phòng thật, kèm video quay vòng. **Không** chỉ dùng dải ảnh 2D từ góc máy game như lần QA trước: góc máy game che mất lỗi hướng và lỗi chiều sâu.

Repo: `/root/babylove`, nhánh `main` @ b02e329. Máy là VPS 4 nhân, không GPU (Chrome dùng SwiftShader, chậm). Blender 5.3 qua flatpak, luôn chạy qua khoá:
`flock /tmp/babylove-blender.lock flatpak run org.blender.Blender -b --factory-startup -P <script abs> -- ...`

**Chỉ review. KHÔNG sửa src/, tests/, config, asset hay script có sẵn. KHÔNG commit.** Script và file tạm của cậu đặt trong thư mục output bên dưới.

### Các bộ clip (xem `src/config/clipSets.ts`, `src/core/clipSet.ts`, `docs/ART_3D.md`)
- `public/assets/3d/char_baby_boy_newborn_tripo_v1.glb`: 53 clip Blender (idle theo tư thế stand/highchair/tub/lie/bassinet/sleep, 27 `react_*` additive, fall_asleep, wake_up, grasp, wave_arms, idle_bounce). Dùng khi `?meshy=false` (mặc định).
- `..._tripo_v1_meshy.glb`: 4 clip chuỗi nôi (`?meshy=true`).
- `..._tripo_v1_meshy_all.glb`: 29 clip Meshy toàn thân (`?meshy=all`).
- Bản build chưa tối ưu ở `assets/3d/build/`; nguồn thô Meshy/Tripo ở `~/cloudfly/work/Personal/babylove/assets/`.
- Script review cũ để tham khảo: `assets/3d/scripts/meshy_room_review.py` (đặt bé vào phòng theo anchor/camera của `src/config/screens.ts`, scale 0.86), `tripo_review_closeups.py`, `docs/team/tools/*.mjs`, `scripts/smoke.mjs`.

### Dữ kiện LEAD đã đo (cần xác minh, đừng tin mù)
- Nhiều idle Blender chỉ có khoá thưa, nội suy LINEAR: `stand_idle` ~4 key/s, `lie_idle` ~4, `highchair_idle` ~7, `bassinet_idle` ~3, `sleep_idle*` ~3–4. Với LINEAR, vận tốc góc đổi đột ngột ở mỗi key → có thể là nguồn "giật/máy móc".
- Sampler STEP có rất nhiều (Meshy 3807), nhưng LEAD kiểm thấy toàn là track hằng số → có lẽ vô hại.
- Pipeline `scripts/assets3d.ts` có chạy `resample()` (gltf-transform) → có thể đã xoá bớt key.
- Clip Meshy ~30 fps, 153 channel.

### Những gì phải tìm, với MỌI clip
1. **Sai hướng:** bé quay mặt/thân sai hướng so với phòng và camera; đầu, tay, chân xoay ngược chiều mong đợi (ví dụ quay đầu sang trái trong khi phải nhìn sang phải, cúi thay vì ngửa); trục xương bị lật (gimbal, quaternion đổi dấu → xoay vòng dài 300° thay vì 60°); root/hip trôi hoặc xoay khiến bé lệch khỏi ghế/chậu/nệm; clip phản ứng và look-at kéo ngược nhau.
2. **Giật:** pop ở điểm nối vòng lặp (khung cuối ≠ khung đầu); gai vận tốc/gia tốc góc; khoá quá thưa; chuyển clip không mượt (crossfade quá ngắn, nhảy tư thế); chồng additive làm vượt khớp; rung (jitter) tần số cao từ Meshy.
3. Kèm theo: giãn/gập méo da, xuyên vật thể, trượt chân, biên độ quá nhỏ hoặc quá lớn so với một em bé sơ sinh.

### Báo cáo
`REPORT.md` tiếng Việt trong thư mục output: bảng từng clip (bộ, tên, tư thế, điểm 1–5, lỗi cụ thể có số đo, ảnh/video chứng minh, nguyên nhân gốc: dữ liệu clip / retarget / rig-skin / code runtime / pipeline tối ưu), mục riêng **"Sai hướng"** và **"Giật"** liệt kê mọi trường hợp; xếp hạng 10 lỗi nặng nhất; hướng sửa cụ thể, khả thi. Kết luận rõ bộ nào tốt nhất hiện tại. Trung thực, đừng nương tay, **không kết luận khi chưa tự xem ảnh/video** (dùng Read để xem PNG).

## Phần việc của ART: dữ liệu clip, xem offline trong Blender

1. Viết script Blender riêng (trong thư mục output) dựng bé + từng clip trong phòng thật của tư thế đó (theo `src/config/screens.ts`). Clip additive `react_*` phải áp lên idle của tư thế tương ứng như trong game (đọc `src/game/baby/TripoClips.ts` để biết cách ghép), không xem trần.
2. Với mỗi clip: một sheet nhiều góc (≥6 góc 3D quanh bé × ≥8 thời điểm, đánh dấu thời gian) và một video quay vòng ngắn (camera orbit 360° trong lúc clip chạy, Eevee, độ phân giải nhỏ cho nhanh; có thể ghép bằng ffmpeg nếu có, nếu không thì xuất chuỗi PNG + GIF bằng Python). Ưu tiên clip idle và clip phản ứng chủ dự án thấy nhiều nhất.
3. Đo định lượng bằng Python trong Blender, lấy mẫu 60 fps: vận tốc và gia tốc góc từng xương (đánh dấu gai), độ lệch khung đầu-cuối của clip loop, hướng xoay đầu/thân so với phòng, khoá thưa, quaternion đổi dấu, root/hip trôi. Vẽ biểu đồ đường cong cho clip tệ nhất.
4. So sánh file trong `public/` (đã tối ưu) với `assets/3d/build/` (chưa tối ưu) để xem `resample()`/quantize có làm hỏng chuyển động không.

Chạy Blender tuần tự qua flock; máy chỉ có 4 nhân và DEV cũng đang chạy Chrome song song, nên giữ render nhẹ.
