# ART — A5.M1 Sửa dữ liệu clip Blender (theo review hoạt ảnh lần 3)

Repo `/root/babylove`, nhánh `main` @ b296794. Chủ dự án duyệt (2026-12-09): **lấy bộ Blender làm nền và sửa tận gốc**. DEV (Codex) đang sửa runtime song song trong `src/` và `tests/`: **cậu KHÔNG được sửa src/, tests/, scripts/**. Phạm vi của cậu: `assets/` (script Blender trong `assets/3d/scripts/`, `assets/3d/build/`, `public/assets/3d/` qua `npm run assets:3d`, ảnh review). Không commit (LEAD commit).

Đọc trước: `assets/previews/3d/motion-review-3/lead/REPORT.md`, `.../art/REPORT.md` (review của chính ART lần trước, có số đo), `.../codex/REPORT.md` (mục "Giật" và "10 lỗi nặng nhất"), `docs/ART_3D.md` (§13 pipeline, tên clip). Script và dữ liệu đo lần trước: `assets/previews/3d/motion-review-3/art/scripts/` (`analyze.ts` tính lại bằng THREE.AnimationMixer + sanitizer thật) và `art/data/`. Bản đầy đủ (sheet, video) ở `~/cloudfly/work/Personal/babylove/assets/qa/motion-review-3/`.

Blender 5.3, luôn chạy qua khoá: `flock /tmp/babylove-blender.lock flatpak run --filesystem=/root/babylove org.blender.Blender -b --factory-startup -P <script abs> -- ...`. Script là nguồn gốc của asset: mọi thay đổi phải nằm trong script (`tripo_reactions.py`, `tripo_sleep.py`, `tripo_poses.py`, `tripo_clips.py`, `meshy_retarget.py`…), chạy lại được từ đầu.

## Việc phải làm (theo thứ tự ưu tiên)
1. **Bỏ IK flip cánh tay** ở mọi clip bị nêu: react_laugh*, react_giggle*, react_refuse_lie, react_yawn_lie, react_yawn_sleep, react_wake, fall_asleep, wake_up, lie_idle_c, lie_idle_d (và mọi clip khác cậu đo thấy). Bake IK→FK **từng khung** với pole cố định, rồi bước sửa flip: bước quay của một xương > 25° trong 1/30 s thì giải lại (giữ quaternion cùng bán cầu, nội suy qua tư thế liền kề). Không chỉ làm mượt cho qua: tư thế phải giữ ý đồ động tác.
2. **Idle mượt:** mọi idle (stand/highchair/tub/lie/bassinet/sleep, cả _b/_c/_d) dùng Bezier/auto-clamped thay cho LINEAR thưa, xuất dạng mẫu 30 fps; khớp cả tư thế lẫn vận tốc ở điểm nối vòng (seam ≤ 1°, nhảy vận tốc nhỏ). Giữ biên độ "sống" (thở, cựa nhẹ), không làm cứng.
3. **highchair_idle:** thay bằng bản lấy từ `meshy_highchair_idle` (ART và Codex đều đánh giá tốt hơn): retarget lên rig Tripo, lọc thông thấp ~6 Hz, khoá trôi hông, giữ track ngón tay từ bản Blender (Meshy không có ngón), xuất **cùng tên `highchair_idle`** trong GLB chính để game dùng ngay. Sửa luôn 5 cú búng cẳng tay trái (0.47/2.47/2.8/3.13/4.67 s) ở highchair_idle_b/_c/_d nếu có.
4. **Phản ứng trong nôi:** tạo `react_<key>_sleep` additive tham chiếu `bassinet_idle` (thay cho việc blend về khung 0 của lie_idle), cho mọi key mà `*_lie` đang có. Tên mới: ghi vào `docs/ART_3D.md`; DEV sẽ nối vào code ở T5.M2.
5. **Chân trái/phải:** thêm `react_kick_L` / `react_kick_R` (theo từng tư thế như react_kick hiện có) để chạm chân nào đá chân đó. Ưu tiên thấp, làm nếu còn thời gian.
6. **Ngân sách:** GLB chính ≤ 1,7 MB sau tối ưu, meshopt, **không bao giờ Draco**. `npm test` (tests/assets) phải vẫn xanh: không đổi tên/bỏ clip đang có.

## Nghiệm thu (tự làm trước khi báo)
- Chạy lại `analyze.ts` của cậu trên GLB mới trong `public/`: **mọi clip raw** tay ≤ 400°/s, đầu ≤ 250°/s, idle/sleep ≤ 120°/s, seam ≤ 1°. Bảng trước/sau từng clip.
- Đo **cả sau sanitizer hiện tại** và **không qua sanitizer** (sanitizer sẽ bị nới ở T5.M2, dữ liệu phải sạch tự thân).
- Render lại sheet nhiều góc 3D (≥ 6 góc × 8 thời điểm) + video orbit cho các clip đã sửa, đặt trong phòng thật; **tự xem bằng Read** từng sheet, cận 3× tay/vai; coi bất đối xứng hay xuyên vật là lỗi.
- Ghi `assets/previews/3d/motion-fix-A5M1/REPORT.md` (tiếng Việt): đã sửa gì, script nào, số đo trước/sau, ảnh, điểm còn chưa đạt (trung thực).
