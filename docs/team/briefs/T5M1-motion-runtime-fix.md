# DEV (Codex) — T5.M1 Sửa runtime hoạt ảnh (theo review hoạt ảnh lần 3)

Repo `/root/babylove`, nhánh `main`. Chủ dự án duyệt (2026-12-09): lấy bộ Blender làm nền, sửa tận gốc. ART đang sửa dữ liệu clip song song trong `assets/`: **cậu KHÔNG sửa assets/ hay public/assets/**. Phạm vi: `src/`, `tests/`, `scripts/`. Không commit (LEAD commit). Theo `CONVENTIONS.md` và `CLAUDE.md`: số liệu vào `src/config/`, logic thuần trong `src/core/` có test, chuỗi UI qua `t()`.

Đọc trước: `assets/previews/3d/motion-review-3/lead/REPORT.md`, `.../codex/REPORT.md` (báo cáo của chính cậu, có file:dòng), `.../art/REPORT.md`. Harness và trace lần trước còn nguyên ở `playwright-report/review3/` (`node playwright-report/review3/run.mjs <rooms|clips|gestures|sleep-long|transitions|natural|pet-long>`).

## Việc phải làm
1. **Secondary motion khi khóc** (`src/core/secondaryMotion.ts` nhánh khóc, áp ở `BabyController.ts` sau mixer): thay bật/tắt boolean bằng envelope trọng số (vào/ra mượt, hoặc bám trọng số clip đang phát); đồng bộ co cẳng tay/ngón với trọng số; không cộng chồng khi clip toàn thân đã co tay. Áp cho mọi lớp procedural đổi theo boolean khác nếu có. Mục tiêu: không còn bước > 3°/khung ở xương tay khi vào/ra khóc, soothe chen ngang, đổi phòng.
2. **Bình sữa** (`src/game/CareProps.ts`, `config/itemTray.ts`): trục bình lấy theo forward/up của **đầu** (cùng khung với mốc `mouth`), tilt có giới hạn, núm vào miệng, thân bình đi ra phía trước, không che mắt. Đúng ở cả ba chế độ `?meshy=`.
3. **Pet giữ khi vuốt lâu:** khi clip phản ứng full-body (Meshy, `loop:false`) hết mà vẫn đang vuốt, không để trọng số rơi về 0 (dùng tư thế giữ/loop khớp, hoặc chuyển về clip giữ của Blender).
4. **Chuyển clip:** fade phản ứng toàn thân 220 → 350–400 ms (config); blend về lieBase ở nôi: tạm kéo dài fade ≥ 500 ms và chỉ áp cho tay (ART sẽ có `react_*_sleep` để bỏ hẳn ở T5.M2).
5. **Gaze:** giảm vọt quá đích khi đổi hướng nhanh (góc đích suy từ khung tham chiếu ổn định theo thân), chia trọng số với pet/recoil trên cùng trục.
6. **Không đụng sanitizer ở task này** (dữ liệu chưa sạch); việc đó là T5.M2.

## Nghiệm thu
- `npm run build`, `npm test`, `npm run lint`, `npm run coverage` xanh; test mới cho phần core (envelope, hướng bình nếu tách được hàm thuần).
- Chạy lại harness 60 Hz cố định: bảng **trước/sau** cho khóc vào/ra (ghế ăn, bồn, Nhà), bình sữa (góc lệch trục so với hướng vào mặt ở 317 ms và 917 ms, cả ba chế độ), vuốt 5 s, chuyển ở nôi, gaze đảo hướng.
- Ảnh góc 3D (≥ 6 góc) cho bình sữa và khóc; ảnh màn hình 360×640 và desktop theo CONVENTIONS.
- Báo cáo `assets/previews/3d/motion-fix-T5M1/REPORT.md` (tiếng Việt, ảnh chọn lọc kèm theo), liệt kê file đã sửa.
