# TASKS

Status: todo / doing / review / done. Owner in brackets.

## M0 — Foundation
- [done] [LEAD] GDD v1.0 approved; CONVENTIONS.md.
- [done] [PIXEL] Palette (32 colors), concept A boy/girl approved, baby size 160 locked via mockups.
- [done] [DEV] T0.1 Project scaffold (Vite + Phaser 3 + TS + Vitest + ESLint), integer-scaled 360×640 portrait boot scene.
- [done] [PIXEL] Newborn pose B1 (bassinet) boy + girl; toddler idle/blink.
- [done] [PIXEL] A0.1 Baby newborn P0 animations (boy + girl, 160×160, bassinet).

## M1 — Core loop (Newborn)
- [done] [DEV] T1.1 Core state: 6 stats, decay, derived states, health rules (pure TS + tests).
- [done] [DEV] T1.2 Save/load + offline catch-up (×0.5, floor 10, max 72 h).
- [done] [PIXEL] A1.1 Bedroom background (day/night), HUD icons, room nav buttons.
- [doing] [DEV] T1.3 EXP/level/stage + coins (branch feat/progression).
- [queued] [DEV] T1.4 Bedroom scene + stat bars + room nav + touch interactions.
- T1.5 Kitchen, Bathroom scenes.
- T1.6 Shop + inventory + newborn items.
- T1.7 Title, create-baby, game-over screens.
- [doing] [PIXEL] A1.2 Newborn items L1–10 (16×16 + 32×32 held).
- [queued] [PIXEL] A1.3 Kitchen bg + food tray.
- [queued] [PIXEL] A1.4 Bathroom bg + baby tub + bath anim + fx.

Rule: continuous mode — after pushing a task, start the next queued one immediately; LEAD reviews in parallel.

## M3D — Chuyển sang 3D (chủ dự án duyệt 2026-11-30; làm trước M2)
Thiết kế: GDD.md §8–9, §12, §15 · docs/TECH_3D.md · docs/ART_3D.md · tham khảo: docs/PLAYTEST_MY_TALKING_TOM.md
Công cụ 3D: Blender 5.3 chạy bằng script (chủ dự án chốt 2026-11-30, ART_3D §13). Các câu GDD §18 còn mở không chặn M3D-0.
Kiểm tra môi trường 2026-11-30: xem docs/TECH_3D.md §14. Còn phải làm trước T3.0: đưa clone DEV về `origin/main`; trước T3.2: cắm lại điện thoại Android (adb).

### M3D-0 — Thử nghiệm (spike)
- [todo] [DEV] T1.8 Luật vắng mặt > 24 giờ (GDD §3.2) trong `core/babyState`/`core/save` + config `absenceResetHours` + test; màn chào đi thẳng tới màn kết thúc; hiển thị hạn quay lại. Làm được ngay trên bản hiện tại (không phụ thuộc 3D).
- [review] [LEAD] D3.0 GDD v2.0 + TECH_3D + ART_3D + báo cáo chơi thử (branch docs/gdd-3d).
- [todo] [DEV] T3.0 three.js + Vite sau cờ `?renderer=3d`, song song Phaser; `#stage` 9:16 + overlay `#ui`; overlay debug (fps, draw call, tam giác).
- [todo] [DEV] T3.1 InputRouter + `core/gesture.ts` (tap/hold/swipe/stroke/drag/spam) + test.
- [todo] [PIXEL] A3.0 Blockout bé sơ sinh (trai) có xương chuẩn + morph `blink`, `smile`, `cry`; blockout Phòng ngủ có `cam_main`, `anchor_baby`, `hit_lamp`. Dựng bằng script Blender trong `assets/3d/scripts/` (ART_3D §13.1), kèm ảnh duyệt.
- [todo] [DEV] T3.2 Nạp blockout qua manifest v2; chạm đầu/bụng → `laugh`/`giggle`; đèn ngủ bật/tắt; đo fps trên Android thật.
- [todo] [LEAD] Gửi ảnh + link chơi thử để chủ dự án duyệt phong cách và hiệu năng.

### M3D-1 — Lõi 3D Sơ sinh
- [todo] [PIXEL] A3.1 Bé sơ sinh trai + gái hoàn chỉnh (mô hình, texture, rig, morph P0, clip P0) — ART_3D §3–6.
- [todo] [PIXEL] A3.2 Phòng ngủ (ngày/đêm), Bếp, Phòng tắm (+ `cam_changing`) — ART_3D §8.
- [todo] [PIXEL] A3.3 Vật phẩm L1–10 (`items_newborn.glb`), tay người lớn, atlas hạt.
- [todo] [DEV] T3.3 BabyController: máy trạng thái `core/animState.ts`, morph mặt, chớp mắt, look-at.
- [todo] [DEV] T3.4 HUD HTML: nút phòng kiêm chỉ số, Sức khoẻ, level/EXP, xu, toast — GDD §12.
- [todo] [DEV] T3.5 Cho ăn 3D (khay, chạm/kéo, bay vào miệng, từ chối) — GDD §8.2.
- [todo] [DEV] T3.6 Tắm 3D (bọt cục bộ, vòi sen, `core/bathCoverage.ts`), khăn ướt, thay bỉm — GDD §8.3.
- [todo] [DEV] T3.7 Ngủ 3D (đèn, ánh sáng đêm, ẩn HUD, ngưỡng thức) — GDD §8.4.
- [todo] [DEV] T3.8 Tương tác chạm theo hit-zone (đầu, má, bụng, tay, chân, vuốt ve, bế, spam) — GDD §8.1.
- [todo] [DEV] T3.9 Cửa hàng HTML (tab, thumbnail render từ mô hình, mua trong ngữ cảnh) — GDD §6.1.
- [todo] [DEV] T3.10 Màn chào, tạo bé, thua cuộc bằng 3D + HTML.
- [todo] [DEV] T3.11 Smoke Playwright 3D (SwiftShader) thay smoke Phaser; kiểm tra save cũ load được.
- [todo] [DEV] T3.12 Gỡ Phaser, `src/scenes/`, asset 2D khỏi `public/` (nguồn 2D chuyển `assets/legacy-2d/`).
