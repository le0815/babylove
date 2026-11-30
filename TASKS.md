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
- [doing] [ART] A3.0b Bé sơ sinh v2 (khối hữu cơ, nhãn cầu riêng + xương eye_L/R, morph P0 + cheek_squish, AO vertex colour, clip pose_bouncer/idle/laugh/giggle/cry/pet/kick/...) + ghế rung trong Phòng ngủ (`anchor_baby` = ghế rung, `anchor_bassinet`, `cam_main` mới). Worktree `~/Documents/babylove-wt/newborn-soft`, nhánh `art/newborn-soft` (chưa merge).
- [todo] [DEV] Sau A3.0b: cập nhật hợp đồng tên trong `src/config/assets.ts` theo báo cáo ART; tư thế `pose_bouncer`/`pose_bassinet` (ngủ nằm nôi, `cam_sleep`); dùng clip thật thay procedural.
- [todo] [LEAD] Test trình duyệt (script CDP trong scratchpad: chạm từng vùng, vuốt ≥120 px logic để thử pet, look-at) + test trên Android qua adb (`adb reverse tcp:4173`, `vite preview`), rồi gửi chủ dự án duyệt.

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
