# Review hoạt ảnh lần 3 — Tổng hợp của LEAD (2026-12-09)

Nguồn: [ART](../art/REPORT.md) (offline, Blender, 96 clip, 93 sheet 7 góc × 8 thời điểm, 93 video orbit) và [Codex](../codex/REPORT.md) (trong game, 86 clip ở bước cố định 60 Hz, 18 video orbit trong phòng, thao tác chạm thật). LEAD đã tự xem các ảnh bằng chứng chính dưới đây.

Trong git chỉ có báo cáo, ảnh chọn lọc, dải gai và script. Bản đầy đủ (sheet, video orbit, trace runtime của Codex trong `playwright-report/review3/`) nằm ở `~/cloudfly/work/Personal/babylove/assets/qa/motion-review-3/`.

## Kết luận
**Chưa đạt ở cả ba chế độ.** "Giật" có ba nguồn độc lập, "sai hướng" chủ yếu ở bộ Meshy và ở bình sữa.

| # | Nguyên nhân | Ai phát hiện | LEAD xác minh |
|---|---|---|---|
| 1 | **IK flip cánh tay trong dữ liệu clip Blender**: xương tay lật 87–165° trong 1 key (raw 1 700–5 200°/s). Ở các clip react_laugh*, react_giggle*, react_refuse_lie, react_yawn_lie/_sleep, react_wake, fall_asleep, wake_up, lie_idle_c/d; highchair_idle búng cẳng tay 5 lần/vòng. | ART + Codex | Đồ thị `art/plot_angular_speed_worst.png`, dải `art/strips/spike_*` |
| 2 | **Sanitizer runtime che lỗi thay vì sửa**: kẹp 360°/s biến flip thành vòng vặn đều 0,3–0,5 s, lệch tư thế tới 178°; cũng cắt mọi chuyển động nhanh của Meshy và head clamp đổi đầu tới 50°. | ART | Đồ thị raw/game |
| 3 | **Lớp secondary motion (code) bật/tắt cứng khi khóc**: tay nhảy 22–26° trong 1 khung (≈1 350–1 550°/s). Tắt lớp này thì còn ≈150°/s. | Codex (A/B) | trace `transitions/*/cry-ab.json` |
| 4 | **Idle Blender key thưa (0,8–4 key/s) nội suy LINEAR**: vận tốc bậc thang, trông máy móc. Có từ lúc làm clip, không do pipeline tối ưu. | LEAD, ART, Codex | Đồ thị stand_idle Head |
| 5 | **Chuyển clip**: phản ứng *_lie ở nôi blend về khung 0 của lie_idle (460–1 417°/s); phản ứng Meshy lệch 26–38° mà chỉ fade 220 ms; pool lie Meshy lệch 98°. | ART | |
| 6 | **Meshy rung tần số cao** (100–340°/s cả khi ngủ). | ART + Codex | Đồ thị meshy_sleep_idle |

**Sai hướng:**
- Bình sữa `meshy=all` dựng đứng trước mắt, lệch ≈118° so với hướng vào miệng (Codex; LEAD thấy rõ trong `codex/selected/binh-sua.png`).
- `meshy_laugh_tub` úp mặt xuống chậu, pitch −70° (LEAD thấy rõ ở t=2,73 s mọi góc).
- `meshy_giggle_stand`, `meshy_kick_stand` xoay thân 45–60° rời camera (LEAD thấy ở sheet).
- `meshy_stand_idle` nhìn sàn suốt clip; `meshy_laugh_highchair` ngửa nhìn trần 61°; các phản ứng Meshy *_lie lăn nghiêng.
- Chạm chân trái/phải ra cùng một clip đá (mất phản hồi theo bên). Gaze đi quá đích ≈10° khi đổi hướng nhanh.
- Không thấy quay vòng dài 300° (three.js slerp đường ngắn).

**Không phải nguyên nhân:** track STEP (đều hằng), `resample()`/quantize (lệch ≤1°), seam vòng lặp (≤0,9°, trừ react_cry_tub).

## Hai bên lệch nhau ở đâu
Codex chọn `meshy=true`, ART chọn `false`. Thực ra hai chế độ này giống nhau ngoài nôi; khác nhau chỉ ở chuỗi ngủ/thức: `false` có IK flip trong fall_asleep/wake_up, `true` dùng Meshy chậm 7,4 s và rung. Cả hai đồng ý `meshy=all` chưa dùng được, và `meshy_highchair_idle` tốt hơn `highchair_idle` Blender.

## Đề xuất của LEAD
Lấy **bộ Blender làm nền** (có ngón tay, đúng hướng, đúng anchor) và sửa tận gốc, chỉ giữ clip Meshy nào đạt.

1. **ART — sửa dữ liệu Blender:** bake IK→FK từng khung với pole cố định + bước sửa flip (>25°/key thì giải lại); idle dùng Bezier, xuất mẫu 30 fps; sửa 5 key cẳng tay highchair_idle; tạo `react_*_sleep` additive so với bassinet_idle.
2. **DEV — sửa runtime:** envelope trọng số cho secondary motion khi vào/ra khóc; trục bình sữa theo hướng đầu; giữ trạng thái pet khi clip Meshy hết; fade phản ứng toàn thân 220 → 350–400 ms; bỏ blend về lieBase ở nôi; sau khi dữ liệu sạch thì sanitizer chỉ còn báo lỗi (hoặc nâng ngưỡng 720°/s) và bỏ head clamp.
3. **Test asset tự động:** tay ≤400°/s, đầu ≤250°/s, idle/sleep ≤120°/s, seam ≤1°, để lỗi không quay lại.
4. **Meshy (nếu vẫn giữ):** lọc thông thấp ~6 Hz, khoá yaw/roll hông ±10°, bỏ meshy_laugh_tub; dùng meshy_highchair_idle cho bếp.
