# TASKS

Status: todo / doing / review / done. Owner in brackets.
Thiết kế: GDD.md (v2.2, 3D) · docs/TECH_3D.md · docs/ART_3D.md · tham khảo: docs/PLAYTEST_MY_TALKING_TOM.md
Công cụ 3D: Blender 5.3 chạy bằng script (ART_3D §13). Làm việc trực tiếp trong thư mục repo (chủ dự án chốt 2026-11-30).

## Đã xong (kế thừa từ bản 2D)
- [done] Logic lõi thuần trong `src/core/` + `src/config/` + test: 6 chỉ số, giảm/hồi, trạng thái, sức khoẻ; lưu/tải + tính bù offline; EXP/level/giai đoạn/xu; túi đồ + hiệu ứng vật phẩm L1–10; phiên phòng, tương tác chạm; tạo game mới, kỷ lục.
- [done] [LEAD] D3.0 GDD v2.x + TECH_3D + ART_3D + báo cáo chơi thử.
- [done] [LEAD] Dọn toàn bộ phần 2D: Phaser, scenes, sprite/mockup/preview, asset trong `public/`, smoke Playwright 2D (nhánh chore/cleanup-2d).

## M3D-0 — Thử nghiệm (spike)
- [done] [DEV] T1.8 Luật vắng mặt > 24 giờ (GDD §3.2) trong `core/babyState`/`core/save` + config `absenceResetHours` + test.
- [done] [DEV] T3.0 Khung three.js + Vite: `#stage` 9:16 + overlay `#ui`; overlay debug `?debug=1` (fps, draw call, tam giác).
- [done] [DEV] T3.1 InputRouter + `core/gesture.ts` (tap/hold/swipe/stroke/drag/spam) + test; chuyển `config/layout.ts` sang `config/ui.ts`.
- [done] [ART] A3.0 Blockout bé sơ sinh (trai) có xương chuẩn + morph `blink`, `smile`, `cry`; blockout Phòng ngủ có `cam_main`, `anchor_baby`, `hit_lamp`. Dựng bằng script Blender trong `assets/3d/scripts/` (ART_3D §13.1), kèm ảnh duyệt.
- [done] [DEV] T3.2 Nạp blockout qua manifest v2; chạm đầu/bụng → `laugh`/`giggle`; đèn ngủ bật/tắt; đo fps trên Android thật: Galaxy S25 FE (SM-S731B, Exynos 2400, Android 17, Chrome), bản build production, tier medium, DPR 1.5, render 576×1024 → **60 fps** ổn định, 6 draw call, 25k tam giác; chạm đầu/bụng/đèn/spam đều đúng (2026-11-30).
- [done] [DEV] Pipeline tài nguyên: manifest v2, `npm run assets:3d` (meshopt; KTX2 chờ cài `toktx`), test hợp đồng `.glb`
- [review] [LEAD] Gửi ảnh + link chơi thử để chủ dự án duyệt phong cách và hiệu năng.

## M3D-0b — Chất lượng ngang Talking Tom (mục tiêu chủ dự án 2026-11-30, GDD v2.3 §17 mục 10–12)
Quyết định: 3D mềm (không viền), không micro, sơ sinh ngồi ghế rung nhìn thẳng camera (~45% chiều cao khung), mô hình vẫn dựng bằng script Blender nâng cấp. Phân công: code = Codex, Blender = subagent Claude, review/merge/docs = LEAD. Tham khảo: docs/REFERENCE_MTT_VISUALS.md.
- [done] [RESEARCH] Ghi chú kỹ thuật đồ hoạ + nhịp phản ứng từ game tham khảo (docs/REFERENCE_MTT_VISUALS.md).
- [done] [DEV] Render 3D mềm: wrap diffuse, rim, AO vertex colour, mắt bóng (PMREM), bóng tiếp xúc multiply, hạt 1 draw call, DPR 2 cho máy mạnh.
- [done] [DEV] Cảm giác nhân vật: spring squash & stretch, look-at ±35°/±20°, phản ứng theo 9 vùng chạm, pet/soothe/pout→cry, lịch hành động rảnh, hạt theo phản ứng, punch-in camera.
- [done] [ART] A3.0b Bé sơ sinh v2 3D mềm (11,9k tam giác, glb 1,2 MB, 20 morph, 13 clip, mắt + xương eye_L/R, AO) + ghế rung, nôi, `cam_main` (bé 45% khung), `cam_sleep`; mí mắt nhắm sạch, đường mi hình học.
- [done] [DEV] Ghép bé v2: hợp đồng tên mới, phòng unlit × ánh sáng nướng, clip thật + morph theo clip, mắt nhìn theo bằng xương, tắt đèn → bé ngủ trong nôi + `cam_sleep` + Zzz, nút "Bật đèn"; vuốt ve liên tục (stroke-start/move/end).
- [done] [LEAD] Test trình duyệt 390×844 + 1920×1080: chạm đầu/má/bụng/tay/chân, vuốt ve, chạm dồn → khóc, tắt đèn → ngủ; 9–10 draw call, 27,5k tam giác. Android: chưa test lại (máy không kết nối 2026-12-01).
- [review] [LEAD] Gửi chủ dự án duyệt M3D-0b.

## M3D-0c — Chuyển sang mô hình bên thứ ba (chủ dự án 2026-12-01, GDD v2.4 §17 mục 13–14)
- [done] [LEAD] Tạo 10 bé bằng Tripo (trai/gái × chuẩn + 4 kiểu tóc) và auto-rig biped; file gốc ở `assets/3d/source/tripo/`.
- [doing] [ART] A3.T1 Kiểm tra rig: dáng ngồi ghế rung, giơ tay, nắm tay, quay đầu; đánh giá trọng số.
- [todo] [ART] A3.T2 Script xử lý: đổi tên xương sang chuẩn ART_3D §4 (hoặc đổi contract), bỏ xương twist nếu thừa, chuẩn hoá chiều cao, chỉnh màu áo, xoá mắt/miệng vẽ sẵn và gắn lớp biểu cảm (atlas mắt/miệng), thêm `hit_*`, clip P0.
- [todo] [DEV] T3.T3 Contract mới trong `config/assets.ts` + test (bỏ morph, thêm atlas biểu cảm, 10 kiểu bé trong manifest), BabyController đổi biểu cảm bằng UV.
- [todo] [DEV] T3.T4 Lưu kiểu bé trong `profile` (bump `SAVE.version`, migration mặc định `v1`), màn chọn kiểu ở T3.10.
- [todo] [LEAD] Phòng + đồ vật từ thư viện CC0, ghi nguồn vào `assets/LICENSES.md`.

## M3D-1 — Lõi 3D Sơ sinh
- [todo] [ART] A3.1 Bé sơ sinh trai + gái hoàn chỉnh (mô hình, texture, rig, morph P0, clip P0) — ART_3D §3–6.
- [todo] [ART] A3.2 Phòng ngủ (ngày/đêm), Bếp, Phòng tắm (+ `cam_changing`) — ART_3D §8.
- [todo] [ART] A3.3 Vật phẩm L1–10 (`items_newborn.glb`), tay người lớn, atlas hạt.
- [todo] [DEV] T3.3 BabyController: máy trạng thái `core/animState.ts`, morph mặt, chớp mắt, look-at.
- [todo] [DEV] T3.4 HUD HTML: nút phòng kiêm chỉ số, Sức khoẻ, level/EXP, xu, toast — GDD §12.
- [todo] [DEV] T3.5 Cho ăn 3D (khay, chạm/kéo, bay vào miệng, từ chối) — GDD §8.2.
- [todo] [DEV] T3.6 Tắm 3D (bọt cục bộ, vòi sen, `core/bathCoverage.ts`), khăn ướt, thay bỉm — GDD §8.3.
- [todo] [DEV] T3.7 Ngủ 3D (đèn, ánh sáng đêm, ẩn HUD, ngưỡng thức) — GDD §8.4.
- [todo] [DEV] T3.8 Tương tác chạm theo hit-zone (đầu, má, bụng, tay, chân, vuốt ve, bế, spam) — GDD §8.1.
- [todo] [DEV] T3.9 Cửa hàng HTML (tab, thumbnail render từ mô hình, mua trong ngữ cảnh) — GDD §6.1.
- [todo] [DEV] T3.10 Màn chào, tạo bé, thua cuộc bằng 3D + HTML.
- [todo] [DEV] T3.11 Smoke Playwright 3D (SwiftShader); kiểm tra save cũ load được.

## M3D-1b — Hoàn thiện gameplay demo 4 màn (2026-12-04, mô hình + hoạt ảnh giữ nguyên)
- [done] [DEV] T4.6 HUD trên (Sức khoẻ, level/EXP, xu), Cửa hàng 4 tab, thưởng EXP/xu, toast lên level, mốc kỹ năng.
- [done] [DEV] T4.7 Màn chào, tạo bé, hướng dẫn lần đầu, quà đăng nhập 7 ngày, màn kết thúc + kỷ lục, luật ngủ/thức (save v5).
- [done] [DEV] T4.8 Tắm (bọt 8 vùng, vòi sen), khăn ướt, thay bỉm, bẩn 3 mức, chạm để cho ăn.
- [done] [DEV] T4.9 Âm thanh CC0 + cài đặt (nhạc/âm/rung), nhu cầu (khóc, nút đỏ, banner), smoke Playwright (`npm run smoke`).
- [done] [DEV/ART] T4.10–T4.13, A4.F1, A4.G2–G4: chạm mọi màn, nhìn theo ngón tay, biểu cảm texture, clip phản ứng, chuỗi ngủ ở nôi, tham số `?meshy=false|true|all` (xem HANDOVER.md).
- [done] [OWNER] Chọn bộ hoạt ảnh: chủ dự án báo hoạt ảnh sai hướng và giật → review lần 3 (`assets/previews/3d/motion-review-3/lead/REPORT.md`); 2026-12-09 duyệt hướng lấy bộ Blender làm nền và sửa tận gốc.

## M3D-1c — Sửa hoạt ảnh (2026-12-09, theo review lần 3)
- [doing] [ART] A5.M1 Sửa dữ liệu clip Blender: bake IK→FK + sửa flip tay, idle Bezier mẫu 30 fps, sửa highchair_idle, `react_*_sleep` cho nôi, đưa meshy_highchair_idle (đã lọc) vào GLB chính.
- [doing] [DEV] T5.M1 Sửa runtime: envelope cho secondary motion khi khóc, trục bình sữa theo đầu, giữ pet khi clip hết, fade phản ứng toàn thân dài hơn, bỏ blend lieBase ở nôi, chạm chân trái/phải khác nhau.
- [todo] [DEV] T5.M2 Sau A5.M1: sanitizer chỉ báo lỗi (bỏ kẹp 360°/s và head clamp), test asset tốc độ góc (tay ≤400°/s, đầu ≤250°/s, idle/sleep ≤120°/s, seam ≤1°), cấu hình clip set mới.
- [todo] [LEAD] Review lần 4 bằng góc 3D (dùng lại harness `playwright-report/review3/` và script ART) trước khi gửi chủ dự án.
- [todo] [LEAD] Test trên Android thật (cần bật lại wireless adb) và so với game tham khảo.
- [todo] [DEV] Sự kiện thời tiết + Tủ thuốc/bệnh (M2).
