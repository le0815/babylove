# T5.F1 — Câu thoại vui nhộn (mở đầu, đăng nhập trong ngày, kết thúc)

DEV = Codex. Làm việc trong /root/babylove trên nhánh main. KHÔNG git commit, KHÔNG chạy dev server ở nền mà không tắt. LEAD sẽ review và commit.
Đọc trước: CLAUDE.md, CONVENTIONS.md, docs/FUNNY_LINES.md (nguồn dữ liệu đã được chủ dự án duyệt).

## Mục tiêu
Game hướng tới teen Việt Nam. Chủ dự án muốn: khi mới bắt đầu, khi kết thúc, và ở phiên đăng nhập đầu tiên trong ngày đều có một câu mở đầu hài hước. Toàn bộ câu phải nằm trong MỘT file cấu hình dễ sửa để chủ dự án tự tuỳ chỉnh sau.

## 1. File dữ liệu câu thoại: src/i18n/funLines.ts (file chủ dự án sẽ sửa)
- Chuyển TẤT CẢ câu trong docs/FUNNY_LINES.md (213 câu, bỏ phần "Câu LEAD thấy ăn nhất" vì trùng) vào file này, giữ nguyên chữ. Chỉ lấy cột "Câu"; bỏ cột độ lầy/nguồn.
- Không có tên người chơi trong game: thay `{player} ơi` → `Bạn ơi` (và `{player}` khác → `bạn`/`Bạn` cho đúng ngữ pháp). Chỉ còn placeholder `{name}` (tên bé).
- Cấu trúc gợi ý (export const funLines = {...} as const, kiểu readonly string[] cho mỗi nhóm):
  - tagline (tagline dưới logo), firstOpen (lần đầu mở game, hiện trên form tạo bé), named (ngay sau khi đặt tên), confirmNew (xác nhận Bé mới)
  - greeting.morning / noon / afternoon / evening / night, greeting.monday / friday / weekend, greeting.streak3 / streak7 / streak30, greeting.comeback (quay lại sau 12–24h)
  - goodbye (kết thúc phiên / bé đi ngủ), gameOver, touch (bé nói khi chạm)
- Đầu file có comment tiếng Việt hướng dẫn chủ dự án: mỗi nhóm hiện khi nào, có thể thêm/xoá/sửa câu thoải mái, `{name}` = tên bé, mỗi nhóm phải còn ít nhất 1 câu, nên ≤ 90 ký tự để vừa màn 360px.
- Các con số (khung giờ, mốc streak, ngưỡng giờ "dỗi", xác suất/cooldown câu chạm, thời gian hiện bong bóng, xác suất dùng câu theo thứ) để ở src/config/funLines.ts (quy tắc: số gameplay chỉ trong src/config). Cũng có comment ngắn.
  - Khung giờ: sáng 5–11, trưa 11–14, chiều 14–18, tối 18–23, khuya 23–5 (giờ địa phương).
  - Mốc streak: 3, 7, 30 (đúng ngày đạt mốc).
  - comeback: offlineHours ≥ 12 (và < 24, vì ≥24 là game over).
  - weekdayChance: 0.4. touchChance: 0.2, touchCooldownMs: 20000. bubbleMs: 4500.

## 2. Logic thuần: src/core/funLines.ts (không DOM, không three; now/offsetMinutes/rng tiêm vào)
- `pickLine(lines, rng, avoid?)` chọn ngẫu nhiên, tránh trùng câu vừa hiện nếu nhóm có >1 câu; `fill(text, name)` thay {name}.
- `dailyGreeting(state: GreetingState | null, now, offsetMinutes, offlineHours, rng)` → `{ state: GreetingState, group, text } | null`.
  - GreetingState = { day: number; streak: number } (ngày lịch theo giờ địa phương, cùng cách tính ngày với core/dailyGift.ts — tái dùng/tách hàm calendarDay, đừng nhân bản logic). Streak KHÔNG quay vòng (khác dailyGift), ngày kế tiếp +1, đứt thì về 1.
  - Chỉ trả câu ở phiên đầu tiên của một ngày lịch mới (day > state.day hoặc state null). Ngoài ra nếu offlineHours ≥ ngưỡng comeback thì trả câu comeback kể cả cùng ngày.
  - Ưu tiên: comeback > streak milestone (3/7/30) > câu theo thứ (Thứ Hai / Thứ Sáu / Thứ Bảy+Chủ nhật, với xác suất weekdayChance) > khung giờ.
- Test đầy đủ trong tests/core/funLines.test.ts (coverage core ≥ 90% mọi chỉ số), gồm ranh giới khung giờ, đổi ngày, đứt streak, timezone offset, ưu tiên nhóm.
- Thêm test tests/i18n (hoặc tương đương): mọi nhóm không rỗng, mọi câu là chuỗi không rỗng, ≤ 100 ký tự, không còn placeholder nào khác ngoài {name}.

## 3. Save
- Thêm `greeting: GreetingState | null` vào SaveData. Bump SAVE.version 5 → 6, cập nhật literal type, newGame, migration 5→6 (greeting: null), validation trong parse(), và test migration.
- Ván mới: greeting đặt là ngày hôm nay, streak 1 (để không hiện câu chào ngày mới ngay sau khi tạo bé — lúc đó đã có câu "named").

## 4. Hiển thị (src/ui + main.ts, đọc chữ từ funLines, không literal mới trong UI)
- Tạo src/ui/SpeechBubble.ts: bong bóng lời thoại của bé, nằm phía trên giữa màn (không che HUD và thanh nav đáy), bo tròn, chữ to dễ đọc, hiệu ứng pop-in nhẹ (CSS transform/opacity, tôn trọng prefers-reduced-motion), tự ẩn sau bubbleMs, chạm để đóng, role="status". Một bong bóng một lúc; câu mới thay câu cũ. Đẹp ở 360×640 và desktop.
- Màn tiêu đề (Lifecycle.welcome): thêm 1 tagline ngẫu nhiên dưới tiêu đề "Baby Love".
- Form tạo bé (Lifecycle create): 1 câu firstOpen ngẫu nhiên phía trên form.
- Dialog xác nhận Bé mới: thay đoạn t('confirmNew') bằng 1 câu confirmNew ngẫu nhiên (mỗi câu đã có cảnh báo xoá bé cũ). Giữ key confirmNew trong vi.ts nếu chỗ khác còn dùng, nếu không thì bỏ.
- Sau khi đặt tên và vào game: bong bóng câu `named` (điền tên bé). Đừng để chồng lên dialog luật chơi/tutorial: hiện sau khi dialog đóng.
- Tiếp tục ván cũ: gọi dailyGreeting; nếu có câu thì lưu state vào save và hiện bong bóng sau khi dialog quà hằng ngày (nếu có) đã đóng.
- Kết thúc phiên: khi người chơi tắt đèn cho bé ngủ (bé chuyển sang asleep do người chơi, không phải lúc load), hiện câu goodbye.
- Game over (Lifecycle.ended): thêm 1 câu gameOver ngẫu nhiên (điền tên bé) dưới tiêu đề, giữ các đoạn hiện có.
- Chạm bé (gesture vuốt ve/tap đang có): với xác suất touchChance và cooldown touchCooldownMs, hiện câu touch. Không hiện khi bé ngủ hoặc đang có dialog.
- Dev hook: thêm `lastBubble` (text hoặc null) vào window.__babylove.

## 5. Kiểm tra và báo cáo
- Chạy và báo kết quả thật: npm run build, npm test, npm run lint, npm run coverage.
- Chụp ảnh headless Chrome (như các task trước, xem scripts/ và tests/smoke nếu có) ở 360×640 và 1280×800: màn tiêu đề có tagline, form tạo bé, bong bóng câu "named" trong game, bong bóng chào ngày mới (giả lập save cũ ngày hôm qua), màn game over. Lưu vào docs/playtest/T5F1/ và liệt kê đường dẫn.
- Cập nhật CLAUDE.md đoạn "Save format" (version hiện tại 6) cho đúng.
- Trả lời: danh sách file đã đổi, quyết định đáng chú ý, kết quả lệnh, đường dẫn ảnh.
