# DEV (Codex) — T5.M2 Nối clip mới, bỏ che lỗi, test tốc độ góc

Repo `/root/babylove`, nhánh `main` @ 47f42ba. Chủ dự án duyệt hướng: **bộ Blender là nền** (`?meshy=false` mặc định). Đã xong: T5.M1 (runtime của cậu, b76b15b) và A5.M1 (ART sửa dữ liệu clip, 47f42ba). Không có ART chạy song song: cậu được sửa `src/`, `tests/`, `scripts/`; **không sửa GLB hay script Blender trong assets/**. Không commit (LEAD commit).

Đọc trước: `assets/previews/3d/motion-fix-A5M1/REPORT.md` (mục "Việc cho DEV" và "Còn tồn tại"), `docs/ART_3D.md` §6.1 (tên clip mới), báo cáo T5.M1 của cậu, `assets/previews/3d/motion-review-3/lead/REPORT.md`.

## Việc phải làm
1. **Clip nôi:** phản ứng khi bé nằm nôi dùng `react_<key>_sleep` (additive trên `bassinet_idle`); bỏ hẳn lớp bù/blend về `lie_idle` (lieBase) ở nôi. `kickSuffixes` của nôi trỏ sang `_sleep`.
2. **Đá chân theo bên:** chạm chân trái → `react_kick_L[_seat|_sleep]`, chân phải → `react_kick_R[...]`; tư thế đứng chưa có clip L/R thì giữ `react_kick_stand`. Logic chọn clip là hàm thuần trong `src/core/` có test.
3. **Sanitizer:** dữ liệu Blender giờ đã sạch. Với bộ Blender, sanitizer **không được sửa clip nữa** (không kẹp 360°/s, không head clamp); chỉ cảnh báo trong dev (`console.warn` khi vượt ngưỡng). Giữ nguyên hành vi hiện tại cho clip Meshy (`?meshy=true|all`) vì dữ liệu Meshy chưa sạch.
4. **`lie_idle_d`** vẫn trượt (139°/s): bỏ khỏi pool idle trong config cho tới khi ART làm lại.
5. **Test asset tốc độ góc** (`tests/assets/`): đọc GLB Blender trong `public/`, lấy mẫu bằng AnimationMixer 60 fps (additive đo trên nền của nó như runtime), kiểm **mọi clip mà config đang dùng**: tay ≤ 400°/s, đầu ≤ 250°/s, idle/sleep ≤ 120°/s, seam vòng lặp ≤ 1°. Ngưỡng đặt trong `src/config/`. Test phải chạy đủ nhanh để không làm `npm test` hay coverage timeout (nếu cần, tách file và giới hạn thời gian hợp lý).
6. **Kiểm skin 8 bit:** ART lưu trọng số skin dạng uint8 và UV uint16 để vừa 1,7 MB. So GLB mới với bản trước (`git show b76b15b:public/assets/3d/char_baby_boy_newborn_tripo_v1.glb`) trong game: cận 3× vai, khuỷu, háng, cổ tay, đùi ở các tư thế đứng/ngồi/nằm/giơ tay; báo có vết gãy da hay méo UV không.

## Nghiệm thu
- `npm run build`, `npm test`, `npm run lint`, `npm run coverage` xanh.
- Chạy lại harness 60 Hz (`playwright-report/review3/`, script T5.M1): bảng trước (b76b15b) / sau cho khóc 380 ms đầu (đã là 5,9°/khung ở ghế ăn), phản ứng ở nôi (cry/laugh/soothe đang 8–10°/khung), các clip đã sửa của A5.M1 trong game, chạm chân trái/phải. Ngưỡng mục tiêu: ≤ 3°/khung ở tay khi chuyển.
- Ảnh góc 3D (≥ 6 góc) cho nôi + chạm chân + cận skin; ảnh màn hình 360×640 và desktop.
- Báo cáo tiếng Việt `assets/previews/3d/motion-fix-T5M2/REPORT.md` kèm ảnh chọn lọc (≤ 5 MB), liệt kê file đã sửa, trung thực điểm chưa đạt.
