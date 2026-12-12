# T5.F1 sửa nhỏ — giữ nguyên luật vắng mặt

Làm trong /root/babylove, KHÔNG commit. Trong T5.F1 bạn đã đổi luật vắng mặt từ "> 24 giờ" thành "≥ 24 giờ". Luật này do chủ dự án duyệt, không được đổi (brief của LEAD viết "< 24" là sai sót của LEAD). Hãy hoàn tác thay đổi đó:
- src/core/save.ts resumeSaved: quay lại `elapsed > absenceResetMs`.
- src/core/funLines.ts dailyGreeting: chỉ trả null khi offlineHours > STATS.absenceResetHours (đúng 24 giờ vẫn được câu comeback).
- Sửa test tương ứng (tests/core/save.test.ts, tests/core/funLines.test.ts) cho ranh giới đúng 24 giờ.
- Hoàn tác toàn bộ phần sửa câu chữ về ranh giới 24 giờ trong GDD.md, CONVENTIONS.md, CLAUDE.md (dòng "Absence reset"), src/i18n/vi.ts nếu có (vd. "từ 24 giờ trở lên", "ít nhất 1 ngày") về như HEAD. Giữ lại các thay đổi khác của T5.F1 trong GDD/CLAUDE.md (greeting, funLines, version 6, lastBubble). Comment trong src/i18n/funLines.ts: "vắng 12 đến 24 giờ".
- Chạy npm run build, npm test, npm run lint, npm run coverage và báo kết quả ngắn gọn; xem `git diff HEAD -- GDD.md CONVENTIONS.md` để chắc chỉ còn thay đổi liên quan funLines.
