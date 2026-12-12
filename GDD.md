# Baby Love — Game Design Document

> Trạng thái: **v2.0 — chuyển sang 3D (2026-11-30). Chủ dự án đã duyệt hướng 3D, phong cách, màn tắm, quy tắc thức dậy và cơ chế vắng mặt quá 24 giờ và công cụ 3D Blender (2026-11-30); lộ trình do LEAD chốt.** Nội dung còn đánh dấu **[ĐỀ XUẤT]** là chưa được duyệt (xem §18); phần còn lại kế thừa từ **v1.0 đã duyệt (2026-11-27)** [buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=b4f4d2db0191806d23dd775d7f1a99c49790c592004762baf4751ce35128a24c].
> Mọi con số là giá trị khởi điểm để cân bằng; trong code chúng nằm ở `src/config/`, không hardcode.
> Nguồn quyết định v1: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=008fad2d7bb2338be42741bea3e64dc72b6d1b363a10f707ff5f523ca0efb05d
> Tài liệu liên quan: [docs/TECH_3D.md](docs/TECH_3D.md) (kỹ thuật 3D) · [docs/ART_3D.md](docs/ART_3D.md) (mỹ thuật 3D) · [docs/PLAYTEST_MY_TALKING_TOM.md](docs/PLAYTEST_MY_TALKING_TOM.md) (báo cáo chơi thử tham khảo) · [CONVENTIONS.md](CONVENTIONS.md) · [TASKS.md](TASKS.md)

## Lịch sử thay đổi
| Bản | Ngày | Nội dung |
|---|---|---|
| 1.0 | 2026-11-27 | Bản 2D pixel art, Phaser 3 — đã duyệt. |
| 2.0 | 2026-11-30 | Chuyển sang **3D trên web** (three.js). Viết lại §1 nền tảng/phong cách, §8 phòng & tương tác (chi tiết từng chức năng chính), §9 nhân vật 3D & hoạt ảnh, §12 màn hình & camera, §15 lộ trình. Bổ sung cơ chế học từ chơi thử My Talking Tom. Giữ nguyên chỉ số, vật phẩm, sự kiện, level, kinh tế. |
| 2.1 | 2026-11-30 | Chủ dự án duyệt: 3D + bỏ pixel art, phong cách toon chibi, màn tắm §8.3.1, quy tắc thức dậy §8.4. Thêm **cơ chế vắng mặt** (§3.2): vắng > 24 giờ → mọi chỉ số về 0 → chơi lại từ đầu. LEAD chốt lộ trình M3D-0 → M3D-1 trước M2. |
| 2.2 | 2026-11-30 | Chủ dự án chốt công cụ 3D: **Blender chạy bằng script** (đã cài Blender 5.3); AI tạo 3D chưa dùng (§17 mục 9). |
| 2.4 | 2026-12-01 | Chủ dự án bỏ tự dựng mô hình: bé tạo bằng **Tripo** (AI tạo 3D + auto-rig), phòng và đồ vật lấy từ thư viện CC0 (Kenney, Poly Haven, Quaternius). Biểu cảm mặt đổi bằng texture mắt/miệng thay cho morph. Màn tạo bé cho chọn **1 trong 5 kiểu** mỗi giới (§2, §17 mục 13–14). |
| 2.3 | 2026-11-30 | Chủ dự án đặt mục tiêu **chất lượng đồ hoạ và cảm giác tương tác nhân vật ngang My Talking Tom** (chỉ học kỹ thuật, nhân vật/hình ảnh vẫn là của Baby Love). Đổi sang **3D mềm** (bỏ viền toon), sơ sinh **ngồi ghế rung nhìn thẳng camera** ở phòng chính (nằm nôi khi ngủ), không dùng micro (§17 mục 10–12). |

## 1. Tổng quan
- **Thể loại:** nuôi thú ảo (virtual pet) kiểu Talking Tom — nuôi **bé** từ sơ sinh.
- **Nền tảng:** web, responsive mobile + PC, chạy trong trình duyệt, không cài đặt. **(Đã duyệt 2026-11-30)** Render 3D bằng **three.js (WebGL 2)** + TypeScript + Vite; giao diện (HUD, cửa hàng, hộp thoại) bằng **HTML/CSS phủ lên canvas**. Build tĩnh. Chi tiết: [docs/TECH_3D.md](docs/TECH_3D.md).
- **Phong cách (đã duyệt 2026-11-30, bỏ hẳn pixel art):** **3D chibi kiểu đồ chơi** — khối tròn mềm, tỉ lệ đầu lớn (đầu ≈ 1/2 chiều cao ở sơ sinh), mắt tròn to, **toon shading** 3–4 dải sáng + viền sáng (rim light) ấm, bảng màu pastel kế thừa `assets/palette.hex`; viền ngoài (nếu dùng) là màu đậm cùng tông, **không viền đen**. Ngoại hình kế thừa **mẫu A** đã chốt. Chi tiết: [docs/ART_3D.md](docs/ART_3D.md).
- **Ngôn ngữ:** tiếng Việt (chuỗi tách riêng để sau thêm ngôn ngữ).
- **Lưu game:** localStorage, không tài khoản, không server.
- **Vòng lặp chính:** xem chỉ số → chăm sóc (cho ăn, tắm, ngủ, chơi, chữa bệnh) → nhận EXP + xu → lên level → mở khoá vật phẩm/sự kiện mới.
- **Vòng lặp phiên (2–5 phút) [ĐỀ XUẤT]:** mở game → bé chào/khóc báo nhu cầu → nút phòng đỏ chỉ đường → vào phòng, làm 1–3 hành động chăm sóc (mỗi hành động có phản ứng 3D rõ ràng, ≤ 3 giây) → bé vui, thanh xanh lại → mua đồ bằng xu vừa nhận → thoát. Không có gì ép chơi liên tục; nhịp chậm kiểu Talking Tom (§17).

### 1.1 Trụ cột thiết kế [ĐỀ XUẤT]
1. **Bé phải "sống":** mọi chạm đều có phản hồi trong ≤ 100 ms (biểu cảm, âm thanh, rung nhẹ nếu thiết bị hỗ trợ). Bé tự thở, chớp mắt, nhìn theo ngón tay.
2. **Chăm sóc bằng tay:** hành động chính là chạm, kéo, chà, nhấn giữ trực tiếp lên bé và đồ vật 3D — không phải bấm nút menu.
3. **Dịu dàng:** không phạt nặng, không bạo lực vui, không quảng cáo, không nạp tiền.
4. **Nhẹ trên điện thoại tầm trung:** 60 fps mục tiêu, tải lần đầu ≤ 8 MB (ngân sách ở [docs/TECH_3D.md](docs/TECH_3D.md)).

## 2. Bắt đầu game
1. Màn chào (bé 3D trong nôi, camera trôi chậm) → **Chơi mới** / **Tiếp tục** (nếu có save).
2. Chọn **bé trai** hoặc **bé gái** (hai mô hình 3D đặt cạnh nhau, chạm để chọn, bé được chọn vẫy tay), rồi chọn **kiểu bé** (5 kiểu mỗi giới, khác nhau ở tóc và nét dễ thương/tinh nghịch, vuốt trái/phải để xem từng bé 3D; mặc định kiểu chuẩn), đặt **tên** (1–12 ký tự). Kiểu bé lưu trong hồ sơ và không đổi được sau khi tạo [ĐỀ XUẤT: cho đổi kiểu trong Cài đặt].

   | Kiểu | Bé trai | Bé gái |
   |---|---|---|
   | chuẩn (`v1`) | trọc, một lọn tóc xoăn trên đỉnh | một lọn tóc + nơ hồng |
   | `h1` | tóc nâu xoăn bồng (dễ thương) | hai bím nhỏ buộc nơ (dễ thương) |
   | `h2` | tóc đen dựng tua tủa (tinh nghịch) | tóc đen bob mái bằng, kẹp dâu (tinh nghịch) |
   | `h3` | tóc đen để chỏm (vui vẻ) | tóc xoăn nâu đỏ, băng đô nơ (dễ thương) |
   | `h4` | tóc nâu đỏ vuốt lệch (tinh nghịch) | tóc đen búi củ tỏi, chun hồng (cả hai) |
3. Vào Phòng ngủ, hướng dẫn ngắn (chạm bé, mở Bếp, cho bú lần đầu). Bắt đầu với **50 xu** và túi đồ: 3 bình sữa, 3 bỉm, 5 khăn ướt, 2 sữa tắm (chủ dự án duyệt 2026-11-28).

### 2.1 Hướng dẫn lần đầu [ĐỀ XUẤT]
Từng bước, có bàn tay chỉ dẫn, không bỏ qua được bước 1–3, bỏ qua được từ bước 4:
1. "Chạm vào bé nhé!" → chạm đầu → bé cười.
2. "Bé đói rồi" → nút Bếp nhấp nháy → vào Bếp.
3. "Chạm bình sữa để cho bé bú" → bé bú.
4. "Kéo bọt xà phòng lên người bé" (Phòng tắm).
5. "Tắt đèn cho bé ngủ" (Phòng ngủ).
6. "Bé cần bạn mỗi ngày! Nếu vắng quá 24 giờ, bé sẽ phải được đưa đi chăm sóc và bạn bắt đầu lại." (thông báo, chạm để đóng — §3.2)

Hoàn thành hướng dẫn: +10 xu (một lần).

## 3. Chỉ số và trạng thái
Tất cả chỉ số 0–100, khởi đầu 80 (Đề kháng 50).

| Chỉ số | Key | Giảm tự nhiên (online, /giờ) | Tăng bằng | Gắn với nút phòng [ĐỀ XUẤT] |
|---|---|---|---|---|
| Sức khoẻ | `health` | không tự giảm (xem dưới) | tự hồi, thuốc, ăn uống tốt | hiển thị riêng (trái tim trên HUD) |
| Đề kháng | `immunity` | −1 | vaccine, vitamin, hoa quả | Tủ thuốc |
| Tâm trạng | `mood` | −5 | chơi, đồ chơi, vuốt ve, cù | Phòng chơi |
| Độ no | `fullness` | −10 | sữa, bột, cháo, cơm… | Bếp |
| Vệ sinh | `hygiene` | −6 | tắm, thay bỉm, khăn ướt | Phòng tắm |
| Năng lượng | `energy` | −8 khi thức, **+25 khi ngủ** | ngủ | Phòng ngủ |

**Sức khoẻ** chịu ảnh hưởng từ các chỉ số khác (mỗi giờ, cộng dồn):
- Độ no = 0 → −10 · Vệ sinh < 20 → −5 · Năng lượng = 0 → −5 · đang Ốm → −6
- Hồi +2 khi không Ốm và Độ no, Vệ sinh, Năng lượng đều ≥ 50.

**Trạng thái** (suy ra từ chỉ số, có thể đồng thời):
- **Đói:** Độ no < 30 → bé mút tay, quấy.
- **Ốm:** do sự kiện/điều kiện (mục 7). Có loại bệnh: *cảm lạnh*, *sốt*, *đau bụng*; mỗi loại chữa bằng thuốc riêng. Ốm thì Tâm trạng giảm ×2 và bé từ chối chơi.
- **Khoẻ mạnh:** không Đói, không Ốm.
- **Tâm trạng hiển thị:** < 30 Buồn · 30–69 Bình thường · ≥ 70 Vui (ảnh hưởng hoạt ảnh idle).

**Offline:** khi mở lại game sau thời gian vắng **≤ 24 giờ**, tính bù thời gian đã qua với tốc độ giảm **×0.5**, và **mọi chỉ số không xuống dưới 10** trong lúc offline. Tối đa 1 sự kiện được tung khi quay lại. Vắng **> 24 giờ**: xem §3.2.

### 3.2 Vắng mặt quá lâu (chủ dự án duyệt 2026-11-30)
- **Thời gian vắng** = `now − lastSeenAt` (`lastSeenAt` cập nhật mỗi lần tự lưu 10 giây và khi ẩn/đóng tab, §14).
- **Vắng ≤ 24 giờ:** tính bù offline như trên (×0.5, sàn 10).
- **Vắng > 24 giờ:** **mọi chỉ số về 0** ngay khi mở game, bỏ qua tính bù và sàn 10 → Sức khoẻ < 1 → **màn kết thúc** (§4), bắt buộc chơi lại từ đầu. Không tung sự kiện.
  - Áp dụng cả khi bé đang ngủ, đang ốm hay đang có sự kiện.
  - Kỷ lục số ngày nuôi tính đến `lastSeenAt` (không tính quãng vắng mặt).
  - Màn chào **không** hiện nút "Tiếp tục" mà đi thẳng vào màn kết thúc. Câu vui hiện dưới tiêu đề, kế đến là dòng "Bé đã chờ bạn hơn 1 ngày…" và lời thoại đã duyệt.
- **Đồng hồ thiết bị bị lùi** (`now < lastSeenAt`): coi thời gian vắng = 0, không phạt, cập nhật `lastSeenAt = now`.
- **Nhắc người chơi** (không có server nên không gửi thông báo đẩy):
  - Màn chào và HUD (khi chạm nút trái tim) hiện "Hãy quay lại trước HH:MM ngày DD/MM" = `lastSeenAt + 24 giờ`.
  - Hướng dẫn lần đầu (§2.1) có một câu giải thích luật 24 giờ.
- Ngưỡng 24 giờ là `STATS.absenceResetHours` trong `src/config/stats.ts` (thay cho `offlineMaxHours` 72 giờ).

**Cảnh báo:** chỉ số < 30 → nút phòng tương ứng chuyển đỏ và nảy nhẹ mỗi 3 giây; Sức khoẻ < 30 → bé có biểu cảm mệt + banner nhắc.

### 3.1 Biểu hiện nhu cầu trên bé 3D [ĐỀ XUẤT]
Bé phải "nói" nhu cầu bằng cơ thể trước khi người chơi nhìn số:

| Điều kiện | Biểu hiện |
|---|---|
| Độ no < 30 | mút tay (`hungry`), thỉnh thoảng nhìn về phía cửa Bếp |
| Vệ sinh < 30 | vài vệt bẩn trên má/tay (texture bẩn trộn theo mức), ruồi nhỏ bay quanh khi < 15 |
| Năng lượng < 30 | ngáp thường xuyên, mí mắt sụp 30% (morph `eyes_sleepy`) |
| Tâm trạng < 30 | `idle_sad`, môi mếu |
| Ốm | má đỏ, sổ mũi (`sick`), khăn chườm khi sốt |
| ≥ 2 chỉ số < 30 | khóc (`cry`) mỗi 20–40 giây cho tới khi được chăm |

## 4. Thua cuộc
- Khi **Sức khoẻ < 1** (kể cả do vắng mặt > 24 giờ, §3.2) → màn kết thúc, **bắt buộc chơi lại từ đầu**: reset xu, đồ, level, chỉ số. Chỉ giữ **kỷ lục** (level cao nhất, số ngày nuôi).
- Lời thoại màn kết thúc: *"Bé mệt quá rồi, bác sĩ đã đưa bé đi chăm sóc. Hãy bắt đầu lại hành trình yêu thương nhé!"* — **chủ dự án đã duyệt 2026-11-28**.
- **[ĐỀ XUẤT]** Hình ảnh 3D: phòng tối nhẹ, nôi trống với chăn gấp gọn và một bông hoa; không hiển thị bé ốm hay xe cứu thương.

## 5. Giai đoạn và level
| Giai đoạn | Key | Level | Ngoại hình / tư thế |
|---|---|---|---|
| Sơ sinh | `newborn` | 1–10 | nằm/được bế, quấn tã |
| Nhũ nhi | `infant` | 11–20 | ngồi, bò, mọc răng |
| Mầm non tập lớn | `toddler` | 21+ (**không giới hạn**) | đứng, đi, nói vài từ |

- EXP cần để lên level L→L+1: `50 + 25 × (L − 1)` (từ level 30 trở đi giữ cố định ở mức level 30 để không quá chậm).
- Không có màn "tốt nghiệp"; level tăng mãi.
- Lên level: +`20 + 5 × L` xu, hiệu ứng pháo giấy 3D, bé vẫy tay. Đổi giai đoạn: cảnh chuyển "Bé đã lớn!" (camera xoay quanh bé, ánh sáng lóe, đổi sang mô hình giai đoạn mới).
- **Mốc kỹ năng** (sự kiện tích cực, hiển thị một lần): L5 biết cười thành tiếng, L11 biết lật/ngồi, L15 biết bò, L21 biết đi, L25 nói "mẹ ơi".

**EXP mỗi hành động:** cho ăn +5 · tắm +8 · thay bỉm +4 · ngủ đủ giấc +10 · chơi đồ chơi +4 · cù/vuốt ve +1 (tối đa 10/giờ) · mini-game +5–15 · chữa khỏi bệnh +10. Hành động khi chỉ số đã đầy (> 90) **không** cho EXP (chống spam).

## 6. Vật phẩm và cửa hàng
- Mua bằng **xu** ở Cửa hàng; nằm trong túi đồ; dùng bằng cách **chạm** hoặc **kéo thả** lên bé (§8).
- **Tiêu hao:** dùng 1 lần. **Bền:** mua 1 lần, dùng mãi (có thời gian hồi).
- Vật phẩm chỉ hiện trong cửa hàng khi đạt level mở khoá (level thấp hơn: hiện ổ khoá + "Mở ở level X").
- Bé **từ chối** đồ ăn khi Độ no > 90 (lắc đầu).
- **[ĐỀ XUẤT] Mỗi vật phẩm có một mô hình 3D nhỏ** (ngân sách ở [docs/ART_3D.md](docs/ART_3D.md)) dùng chung cho khay, cửa hàng, lúc cầm và lúc dùng; không còn bản 16×16/32×32.
- **[ĐỀ XUẤT] Mua trong ngữ cảnh:** khay của mỗi phòng có ô "+" khi hết đồ → mở Cửa hàng đúng tab của phòng đó (Bếp → Ăn, Phòng tắm → Vệ sinh…). Mua xong, món bay vào khay ngay.
- **[ĐỀ XUẤT] Vật phẩm theo phòng:**

| Phòng | Vật phẩm dùng được |
|---|---|
| Bếp | đồ ăn, đồ uống (`milk_bottle`, `baby_cereal`, `fruit_juice`, `porridge`, `rice_meal`, `boxed_milk`, `fruit`, `snack`, `ice_cream`) |
| Phòng tắm | `baby_soap`, `wet_wipe`, `diaper_s`, `diaper_m`, `diaper_cream`, `potty` |
| Phòng ngủ | `music_mobile`, `warm_blanket`, `mini_fan`, `pacifier` |
| Phòng chơi | `rattle`, `teether`, `teddy_bear`, `walker`, `ball`, `blocks`, `toy_car`, `raincoat` |
| Tủ thuốc | `vitamin_d`, `fever_syrup`, `cough_syrup`, `digestive`, mọi vaccine |

Vật phẩm thụ động (`warm_blanket`, `mini_fan`, `raincoat`, `music_mobile`) không vào khay; khi sở hữu, chúng **xuất hiện trong phòng** dưới dạng mô hình 3D (chăn trên nôi, quạt trên bàn, treo nôi xoay trên đầu bé…).

### Sơ sinh (L1–10)
| Key | Tên | Loại | Giá | Hiệu ứng | Mở |
|---|---|---|---|---|---|
| `milk_bottle` | Bình sữa | tiêu hao | 5 | Độ no +30, Tâm trạng +5 | 1 |
| `diaper_s` | Bỉm sơ sinh | tiêu hao | 3 | Vệ sinh +35 | 1 |
| `wet_wipe` | Khăn ướt | tiêu hao | 1 | Vệ sinh +10 | 1 |
| `baby_soap` | Sữa tắm em bé | tiêu hao | 4 | dùng trong màn tắm: Vệ sinh +40, Tâm trạng +5 | 1 |
| `rattle` | Lục lạc | bền (hồi 20 phút) | 10 | Tâm trạng +10 | 1 |
| `pacifier` | Núm ti giả | bền (hồi 30 phút) | 8 | Tâm trạng +8, dỗ nín khóc | 2 |
| `vitamin_d` | Vitamin D giọt | tiêu hao | 6 | Đề kháng +5, Sức khoẻ +3 | 3 |
| `fever_syrup` | Siro hạ sốt | tiêu hao | 15 | chữa *sốt*, Sức khoẻ +10 | 3 |
| `warm_blanket` | Chăn ấm | bền | 20 | giảm 50% tác hại Gió mùa | 4 |
| `vaccine_hepb` | Vaccine viêm gan B | 1 lần duy nhất | 30 | Đề kháng +25 | 2 |
| `vaccine_bcg` | Vaccine lao (BCG) | 1 lần duy nhất | 30 | Đề kháng +25 | 6 |
| `music_mobile` | Treo nôi phát nhạc | bền | 35 | ngủ hồi Năng lượng nhanh ×1.3 | 8 |

### Nhũ nhi (L11–20)
| Key | Tên | Loại | Giá | Hiệu ứng | Mở |
|---|---|---|---|---|---|
| `baby_cereal` | Bột ăn dặm | tiêu hao | 6 | Độ no +35 | 11 |
| `fruit_juice` | Nước ép | tiêu hao | 5 | Độ no +10, Đề kháng +5, Tâm trạng +5 | 11 |
| `diaper_m` | Bỉm size M | tiêu hao | 4 | Vệ sinh +40 | 11 |
| `porridge` | Cháo | tiêu hao | 8 | Độ no +45, Sức khoẻ +2 | 13 |
| `teether` | Đồ gặm nướu | bền (hồi 30 phút) | 12 | Tâm trạng +10; dập sự kiện Mọc răng | 12 |
| `teddy_bear` | Gấu bông | bền (hồi 20 phút) | 25 | Tâm trạng +15 | 14 |
| `diaper_cream` | Kem chống hăm | tiêu hao | 7 | Vệ sinh +15, Tâm trạng +5 | 15 |
| `cough_syrup` | Siro ho | tiêu hao | 12 | chữa *cảm lạnh*, Sức khoẻ +8 | 11 |
| `vaccine_6in1` | Vaccine 6 trong 1 | 1 lần duy nhất | 40 | Đề kháng +30 | 12 |
| `vaccine_measles` | Vaccine sởi | 1 lần duy nhất | 40 | Đề kháng +30 | 18 |
| `walker` | Xe tập đi | bền | 45 | chơi: Tâm trạng +12, Năng lượng −10, EXP ×1.5 | 17 |
| `mini_fan` | Quạt mini | bền | 25 | giảm 50% tác hại Nắng nóng | 16 |

### Mầm non tập lớn (L21+)
| Key | Tên | Loại | Giá | Hiệu ứng | Mở |
|---|---|---|---|---|---|
| `rice_meal` | Cơm | tiêu hao | 10 | Độ no +50, Sức khoẻ +3 | 21 |
| `boxed_milk` | Sữa hộp | tiêu hao | 7 | Độ no +20, Đề kháng +3 | 21 |
| `fruit` | Hoa quả | tiêu hao | 6 | Độ no +15, Đề kháng +5 | 21 |
| `snack` | Bim bim | tiêu hao | 6 | Tâm trạng +15, Độ no +10, Sức khoẻ −2 | 22 |
| `ice_cream` | Kem que | tiêu hao | 8 | Tâm trạng +20, Độ no +5; 15% bị *đau bụng* nếu Đề kháng < 40 | 23 |
| `digestive` | Men tiêu hoá | tiêu hao | 12 | chữa *đau bụng*, Sức khoẻ +8 | 21 |
| `potty` | Bô tập đi vệ sinh | bền | 30 | thay bỉm: Vệ sinh +45, EXP ×2 | 21 |
| `ball` | Quả bóng | bền (hồi 15 phút) | 20 | Tâm trạng +12, Năng lượng −5 | 21 |
| `blocks` | Bộ xếp hình | bền | 40 | mở mini-game Xếp hình | 24 |
| `toy_car` | Ô tô đồ chơi | bền (hồi 20 phút) | 50 | Tâm trạng +18 | 26 |
| `vaccine_flu` | Vaccine cúm | 1 lần / 30 ngày thực | 50 | Đề kháng +20, miễn Dịch cúm 30 ngày | 21 |
| `raincoat` | Áo mưa + ủng | bền | 35 | giảm 50% tác hại Mưa rào | 25 |

Vật phẩm của giai đoạn trước vẫn bán và dùng được ở giai đoạn sau.

### 6.1 Giao diện Cửa hàng [ĐỀ XUẤT]
- Toàn màn hình, bố cục **kệ hàng**: lưới 3 cột, mỗi ô là mô hình 3D xoay chậm (render vào thumbnail lúc tải, không render 3D trực tiếp từng ô để tiết kiệm), tên, giá, số đang có.
- Tab: **Ăn · Vệ sinh · Đồ chơi · Thuốc** (mỗi tab một màu nền pastel riêng). Mở từ khay phòng → nhảy đúng tab.
- Chạm ô → thẻ chi tiết (hiệu ứng, loại, thời gian hồi) + nút **Mua**. Mua thành công: xu bay từ HUD vào ô, âm "ting", số lượng +1. Không đủ xu: nút xám + "Còn thiếu X xu".
- Vật phẩm chưa mở: bóng đen + ổ khoá + "Mở ở level X".
- Không có tiền tệ thứ hai, không có món chỉ mua bằng tiền thật.

## 7. Sự kiện
- Online: cứ **20 phút chơi** tung một lần, xác suất 35% có sự kiện. Offline: tối đa 1 sự kiện khi quay lại.
- Một sự kiện hiện **thông báo + minh hoạ** (cửa sổ phòng 3D đổi thời tiết: mưa, nắng gắt, gió lùa rèm, sấm chớp chiếu sáng phòng), có thời lượng; không chồng 2 sự kiện thời tiết.
- Vật phẩm "giảm tác hại" được áp dụng tự động nếu có trong túi.

| Key | Tên | Mở | Thời lượng | Hiệu ứng |
|---|---|---|---|---|
| `monsoon` | Gió mùa về | L1 | 3 giờ | Đề kháng −15; tung *cảm lạnh*: xác suất `(100 − Đề kháng)/2` % |
| `heatwave` | Nắng nóng | L3 | 3 giờ | Vệ sinh giảm ×2, Năng lượng −10 |
| `thunderstorm` | Mưa rào sấm sét | L2 | 1 giờ | Tâm trạng −15, bé sợ khóc; **bế/vỗ về** (giữ chạm 2 giây) hoàn lại +15 |
| `grandma_visit` | Bà đến chơi | L2 | tức thì | tặng 10–30 xu + 1 vật phẩm ngẫu nhiên đã mở |
| `checkup` | Đi khám định kỳ | L5, mỗi 5 level | tức thì | Sức khoẻ +10, gợi ý vaccine còn thiếu, giảm 20% giá vaccine 1 giờ |
| `fever_wave` | Bé sốt nhẹ | L4 | đến khi chữa | tung *sốt*: xác suất `(100 − Đề kháng)/3` % |
| `teething` | Mọc răng | L11 | 4 giờ | Tâm trạng giảm ×2, bé quấy; `teether` dập sự kiện |
| `mosquito` | Muỗi đốt | L8 | 2 giờ | Tâm trạng −5, Đề kháng −5 |
| `flu_season` | Dịch cúm mùa | L21 | 6 giờ | tung *cảm lạnh* xác suất `100 − Đề kháng` %, miễn nếu có `vaccine_flu` |
| `birthday` | Sinh nhật bé | mỗi 7 ngày thực kể từ ngày tạo bé | 1 ngày | Tâm trạng +30, quà 50 xu, bánh kem trong phòng |
| `festival` | Ngày hội (Trung thu, Tết, 1/6) | theo lịch thực | 1 ngày | trang trí phòng, nhân đôi xu nhiệm vụ |
| `new_friend` | Bạn mới sang chơi | L21 | 1 giờ | Tâm trạng +20, Năng lượng −10 |

Ngoài ra **ốm do điều kiện**: mỗi giờ Vệ sinh < 20 → 10% bị *đau bụng*.

## 8. Phòng và tương tác (kiểu Talking Tom)
Mỗi phòng là một **cảnh 3D nhỏ có camera cố định** (§12). Hàng nút phòng ở dưới kiêm chỉ báo chỉ số; vuốt ngang ở vùng trống (không trúng bé/đồ vật) hoặc bấm nút để chuyển phòng. Đổi phòng: chuyển cảnh mờ 200 ms (không cắt cứng), bé xuất hiện ở tư thế của phòng mới.

| Phòng | Key | Tư thế bé (sơ sinh / nhũ nhi / mầm non) | Đạo cụ 3D chính | Hoạt động |
|---|---|---|---|---|
| Phòng ngủ | `bedroom` | sơ sinh ngồi ghế rung (ngủ: nằm nôi) / ngồi trong cũi / nằm trên giường nhỏ | nôi, đèn ngủ, rèm cửa sổ, treo nôi (nếu có) | phòng chính; ngủ (§8.4); dỗ, ru |
| Bếp | `kitchen` | nằm trên gối ôm nghiêng / ngồi ghế ăn dặm / ngồi ghế ăn dặm | bàn ăn, khay đồ ăn, tủ lạnh (mở Cửa hàng tab Ăn) | cho ăn (§8.2) |
| Phòng tắm | `bathroom` | nằm trong chậu tắm / ngồi trong chậu / ngồi trong bồn | chậu tắm, vòi sen cầm tay, kệ đồ tắm, bàn thay tã | tắm (§8.3), thay bỉm (§8.3.3), khăn ướt |
| Phòng chơi | `playroom` | nằm trên thảm chơi / ngồi trên thảm / đứng | thảm chơi, kệ đồ chơi, cổng mini-game | đồ chơi bền, mini-game (§11) |
| Tủ thuốc | `medicine` | được bế (tay người lớn cách điệu) / ngồi / đứng | tủ thuốc, nhiệt kế, sổ tiêm chủng | thuốc, vaccine, xem bệnh |
| Cửa hàng | `shop` | — (màn giao diện, §6.1) | — | mua vật phẩm |

### 8.1 Tương tác chung với bé (mọi phòng)
Chạm được xác định bằng **raycast vào vùng va chạm gắn theo xương** của bé (không theo toạ độ màn hình), nên vẫn đúng khi bé đổi tư thế.

| Thao tác | Vùng | Phản ứng | Hiệu ứng chỉ số | Hoạt ảnh |
|---|---|---|---|---|
| Chạm | đầu | bé cười | Tâm trạng +1 (tối đa 10/giờ, chung với cù/vuốt ve) | `laugh` |
| Chạm | má **[ĐỀ XUẤT]** | má phồng lún theo ngón tay (squash), bé khúc khích | như trên | `cheek_squish` (morph) + `giggle` |
| Chạm | bụng | cù — bé khúc khích, co chân | như trên | `giggle` |
| Chạm | tay **[ĐỀ XUẤT]** | bé nắm lấy ngón tay người chơi (tay khép lại tại điểm chạm, giữ 1 giây) | như trên | `grasp` (IK tay) |
| Chạm | chân **[ĐỀ XUẤT]** | bé đạp chân vui | như trên | `kick` / `wave_arms` (sơ sinh) |
| Vuốt chậm (≥ 120 px, < 1,5 px/ms) | đầu/thân | xoa đầu — bé lim dim | như trên | `pet` |
| Giữ chạm 2 giây | bất kỳ | bế/vỗ về, dỗ nín khóc | dừng khóc; sự kiện sấm sét hoàn +15 | `soothe` (camera tiến gần 10%) |
| Chạm > 6 lần trong 3 giây | bất kỳ | bé khó chịu, mếu; tiếp tục chọc → khóc | Tâm trạng −2 | `refuse` → `cry` |
| Chạm lúc bé ngủ **[ĐỀ XUẤT]** | bất kỳ | bé cựa mình, nhăn mặt, ngủ tiếp (không thức) | — | `sleep_stir` |
| Chạm lúc bé khóc | bất kỳ | bị bỏ qua, chỉ giữ chạm (dỗ) có tác dụng | — | — |

- **Nhìn theo ngón tay [ĐỀ XUẤT]:** khi người chơi đặt/kéo ngón tay, đầu và mắt bé xoay về phía điểm chạm (look-at, giới hạn ±35° ngang, ±20° dọc, làm mượt 150 ms). Khi rảnh, bé nhìn camera.
- **Hành động rảnh:** cứ 5–12 giây bé tự làm một hành động ngẫu nhiên: chớp mắt, ngáp, nhìn quanh, đá chân/quơ tay, vẫy tay. Thở (ngực phồng xẹp) và chớp mắt chạy liên tục, trộn đè lên mọi hoạt ảnh.
- **Ưu tiên hoạt ảnh:** phản ứng chạm > hành động chăm sóc đang diễn > nhu cầu (§3.1) > rảnh > idle. Phản ứng mới ngắt phản ứng cũ bằng cross-fade 150 ms.

### 8.2 Cho ăn (Bếp)
**Bố cục:** camera nhìn ngang tầm bàn ăn; bé ở giữa; **khay đồ ăn** là băng chuyền 3 ô ở mép dưới khung 3D (trên hàng nút phòng), vuốt ngang trên khay để cuộn. Dưới mỗi ô là số lượng. Hết món → ô cuối là "+" mở Cửa hàng tab Ăn.

**Thao tác [ĐỀ XUẤT]:**
1. **Chạm** món trên khay → món bay theo đường cong (0,4 giây) tới miệng bé. *Hoặc* **kéo thả** món lên vùng miệng/đầu bé (giữ cách cũ cho người quen kéo).
2. Nếu Độ no > 90 → bé quay mặt, lắc đầu (`refuse`), món bay về khay, không trừ vật phẩm.
3. Nếu hợp lệ → bé ăn:
   - Sơ sinh, `milk_bottle`: tay người lớn cách điệu cầm bình kề miệng, bé bú (`eat`, mút 3 nhịp, 2 giây), bình vơi dần (morph/scale chất lỏng).
   - Nhũ nhi trở lên, đồ ăn thìa (`baby_cereal`, `porridge`, `rice_meal`): thìa bay tới, bé há miệng (`mouth_open`), nhai (`eat`, 2 giây).
   - Đồ uống (`fruit_juice`, `boxed_milk`): ống hút, bé mút.
   - Đồ cầm tay (`fruit`, `snack`, `ice_cream`): bé cầm bằng hai tay, cắn 2 miếng.
4. Kết thúc: bé liếm môi, cười (`idle_happy`), số nổi "+30 🍼", trừ 1 vật phẩm, cộng EXP/xu theo §5/§10.
5. **[ĐỀ XUẤT, P1] Ợ hơi:** sau `milk_bottle`, 30% bé cần ợ hơi — bé nấc nhẹ; người chơi **giữ chạm 2 giây** để vỗ lưng → bé ợ "ợ~", Tâm trạng +3. Bỏ qua thì không phạt.
6. Bé không ăn khi đang ngủ (chạm khay → toast "Bé đang ngủ").

**Ghi chú cân bằng:** không có cơ chế béo/thuốc giảm mỡ (khác Talking Tom); chặn ăn quá no bằng ngưỡng 90 là đủ.

### 8.3 Tắm và vệ sinh (Phòng tắm)
#### 8.3.1 Tắm (chủ dự án duyệt 2026-11-30)
Màn tắm là chuỗi 3 bước trên bé trong chậu, mỗi bước có chỉ dẫn bàn tay:
1. **Xoa xà phòng:** chạm chai `baby_soap` trên khay (trừ 1 chai; nếu hết → "+" mở Cửa hàng tab Vệ sinh). Chai biến thành **bông tắm** dưới ngón tay.
2. **Chà:** kéo bông tắm trên người bé → **bọt bám đúng vị trí chà** (bọt là các khối hạt/decal gắn vào xương gần nhất, tối đa 40 cục bọt). Bong bóng xà phòng bay lên khi chà nhanh. Bé nhắm mắt thích thú, khúc khích (`bath`). Đồng hồ ngầm: **độ phủ bọt** = tỉ lệ 8 vùng cơ thể (đầu, mặt, ngực, bụng, 2 tay, 2 chân) đã có bọt.
3. **Xả nước:** khi độ phủ ≥ 50%, **vòi sen** hạ xuống. **Nhấn giữ** vòi sen → nước chảy, người chơi kéo vòi sen qua lại trên bé (vòi sen theo ngón tay theo trục ngang) → bọt dưới dòng nước tan dần.
4. **Kết thúc:** khi hết bọt (hoặc sau 20 giây xả) → khăn tắm quấn bé, bé lắc người, lấp lánh sạch sẽ.
   - Vệ sinh tăng `40 × độ phủ bọt` (tối thiểu 20 nếu đã dùng xà phòng), Tâm trạng +5, EXP tắm +8.
   - Nếu thoát giữa chừng: chai xà phòng đã dùng không hoàn lại; Vệ sinh tăng theo phần bọt đã được xả.
- Bé ốm *cảm lạnh*: tắm vẫn được nhưng Tâm trạng không tăng (bé run nhẹ).

#### 8.3.2 Khăn ướt
Chạm `wet_wipe` → khăn trong tay; **chà** lên vùng bẩn → vệt bẩn mờ dần → Vệ sinh +10 khi chà đủ 1,5 giây. Không cần chậu, dùng được ở Phòng tắm (và **[ĐỀ XUẤT]** ở Bếp sau khi ăn: má dính thức ăn).

#### 8.3.3 Thay bỉm
- Bỉm cần thay khi Vệ sinh < 50 (bé nhăn mặt, có biểu tượng bỉm trên nút Phòng tắm). Vệ sinh ≥ 50 thì chạm bỉm → bé lắc đầu, không trừ.
- Thao tác: chạm `diaper_s`/`diaper_m` → camera chuyển sang **bàn thay tã** (bé nằm ngửa) → kéo bỉm cũ ra (vuốt xuống) → (tuỳ chọn) chạm `diaper_cream` → kéo bỉm mới lên bé → bé đạp chân vui. Tổng ≤ 6 giây.
- Hiệu ứng theo bảng §6; `potty` (mầm non) thay cho thay bỉm: bé ngồi bô, chờ 2 giây, vỗ tay.

#### 8.3.4 Bẩn hiển thị
Vệ sinh < 50: vết bẩn trên texture bé hiện dần (3 mức: < 50, < 30, < 15). Vệ sinh ≥ 70: bé "thơm" — thỉnh thoảng có lấp lánh nhỏ.

### 8.4 Ngủ (Phòng ngủ)
- **Tắt đèn:** chạm **đèn ngủ 3D** trong phòng (hoặc nút đèn trên HUD) → ánh sáng phòng giảm dần trong 1 giây sang tông đêm (xanh tím, đèn ngủ hắt cam nhẹ), rèm khép. Bé lim dim (`yawn` → `sleep`), "Zzz" nổi lên.
- **Khi ngủ:** Năng lượng +25/giờ (×1.3 với `music_mobile` — treo nôi xoay và phát nhạc); chỉ số khác giảm ×0.5 (đã duyệt). **[ĐỀ XUẤT]** HUD trên ẩn bớt (chỉ giữ Sức khoẻ và nút đèn), nhạc nền đổi sang bản ru. Các phòng khác vẫn vào được để mua/xem đồ, nhưng bé ở yên trong nôi Phòng ngủ: khay các phòng bị khoá và chạm vào hiện toast "Bé đang ngủ".
- **Ru ngủ [ĐỀ XUẤT]:** khi bé thức mà Năng lượng < 30, giữ chạm 2 giây lên bé ở Phòng ngủ → bé ngáp và tự ngủ (tắt đèn tự động).
- **Thức dậy (chủ dự án duyệt 2026-11-30):**
  - Bật đèn khi Năng lượng ≥ 30 → bé dụi mắt, vươn vai, cười (`wake`).
  - Bật đèn khi Năng lượng < 30 → bé **vẫn thức** nhưng quấy khóc (`cry`), Tâm trạng −10, cần dỗ (giữ chạm). Không dùng thuốc/khoá cứng như Talking Tom để người chơi vẫn tự quyết.
  - Năng lượng đạt 100 khi online → bé tự thức sau 1 phút (dụi mắt, đèn tự bật). Offline: không tự thức (giữ quy tắc T1.1).
- **Ngủ đủ giấc:** EXP +10 khi bé được ngủ liên tục từ < 50 lên ≥ 90 Năng lượng.
- Chạm bé khi ngủ: xem §8.1.

### 8.5 Đồ chơi (Phòng chơi) và thuốc (Tủ thuốc)
- **Đồ chơi bền:** chạm đồ chơi trên kệ → đồ chơi bay tới bé, bé chơi 3 giây với hoạt ảnh riêng (lắc lục lạc, ôm gấu, đẩy ô tô…). Đồ chơi đang hồi: mờ đi + vòng hồi đếm ngược quanh biểu tượng.
- **Thuốc:** chạm thuốc → thìa/ống nhỏ giọt bay tới miệng, bé nhăn mặt (`refuse` nhẹ) rồi nuốt. Thuốc sai bệnh: bé lắc đầu, không trừ.
- **Vaccine:** chạm → cảnh ngắn: bông gòn, kim tiêm cách điệu không nhọn, bé mếu 1 giây rồi được tặng sticker ngôi sao (dán lên sổ tiêm chủng 3D trong Tủ thuốc).

## 9. Nhân vật 3D và hoạt ảnh của bé
**[ĐỀ XUẤT]** Thay bộ sprite 160×160 bằng **mô hình 3D có xương (skinned mesh) + morph target cho khuôn mặt**. Thông số mô hình, xương, morph và ngân sách: [docs/ART_3D.md](docs/ART_3D.md).

- **Mỗi giai đoạn một mô hình** (sơ sinh, nhũ nhi, mầm non), cùng bộ xương chuẩn và cùng tên morph, để dùng chung logic hoạt ảnh.
- **Trai/gái:** cùng thân, khác lưới tóc, phụ kiện và trang phục (bé gái: tóc mái lượn sóng, 2 túm buộc nơ, nơ hồng đỉnh đầu, mi cong, váy xoè viền ren — theo mẫu A đã chốt [source: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=53fcd89c96b1736ede81a02c73330d1a567a9efe2ad2eabb441b0a055459bc31]).
- **Tư thế theo giai đoạn** (kế thừa quyết định v1 [source: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=b9750a41680668cb2008f1ded4560caa15592277e2b828be3a11ee57c78e98ba]): sơ sinh **ngồi tựa trong ghế rung (bouncer) nhìn thẳng camera**, chiếm ~45% chiều cao khung hình ở phòng chính; **nằm ngửa trong nôi mây** chỉ khi ngủ (đổi 2026-11-30, §17 mục 11; trước đó sơ sinh luôn nằm nôi [source: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=d64b6de22fa88aee13b9c5ae4d6143b74efba76f25c530f81c33ed208971fad4]); nhũ nhi ngồi; mầm non đứng.
- **Biểu cảm khuôn mặt** do morph target điều khiển, trộn độc lập với hoạt ảnh thân (thân có thể đang `eat` trong khi mắt vẫn chớp).

| Key | Mô tả | Thân (clip xương) | Mặt (morph) | Ưu tiên |
|---|---|---|---|---|
| `idle_happy` / `idle_normal` / `idle_sad` | thở + chớp mắt, theo Tâm trạng | `idle` (thở) | `smile` / — / `frown` + chớp | P0 |
| `blink` | chớp mắt | — | `blink` | P0 |
| `yawn` | ngáp | `yawn` | `mouth_open`, `eyes_closed` | P0 |
| `look_around` | nhìn quanh | `look_around` (cổ) | — | P0 |
| `kick` / `wave_arms` / `crawl_wiggle` | đá chân (mầm non) / quơ tay (sơ sinh) / chồm bò (nhũ nhi) | clip riêng | `smile` | P0 |
| `laugh` | chạm đầu / vui | `laugh` | `smile_open`, `eyes_happy` | P0 |
| `giggle` | bị cù bụng | `giggle` (co người) | `smile_open`, `eyes_happy` | P0 |
| `cry` | khóc | `cry` (run vai) | `cry`, `brows_sad` + nước mắt (hạt) | P0 |
| `eat` | bú bình / nhai | `eat` | `mouth_suck` / `chew` | P0 |
| `refuse` | lắc đầu từ chối | `refuse` | `pout` | P0 |
| `sleep` | ngủ, "Zzz" | `sleep` (thở chậm) | `eyes_closed` | P0 |
| `wake` **[mới]** | dụi mắt, vươn vai | `wake` | `eyes_sleepy` → 0 | P0 |
| `pet` | lim dim khi được xoa | `pet` (nghiêng đầu theo tay) | `eyes_happy` | P0 |
| `bath` | vẫy nước, khúc khích trong chậu | `bath` | `smile_open` | P0 |
| `cheek_squish` **[mới]** | má lún theo ngón tay | — | `cheek_squish_L/R` | P1 |
| `grasp` **[mới]** | nắm ngón tay | IK tay | `smile` | P1 |
| `soothe` **[mới]** | được bế vỗ về | `soothe` (lắc nhẹ) | `eyes_sleepy` | P1 |
| `sleep_stir` **[mới]** | cựa mình khi bị chạm lúc ngủ | `sleep_stir` | `frown` nhẹ | P1 |
| `hungry` | mút tay | `hungry` | `mouth_suck` | P1 |
| `sick` | mặt đỏ, sổ mũi | `sick` | `brows_sad`, má đỏ (texture) | P1 |
| `celebrate` | lên level | `celebrate` | `smile_open` | P1 |
| `scared` | sợ sấm | `scared` | `eyes_wide`, `mouth_o` | P2 |

Mặt, tỉ lệ đầu và phong cách giữ theo mẫu A ở mọi giai đoạn. Điểm neo của bé trong mỗi phòng là một **empty `anchor_baby`** trong cảnh phòng (thay cho toạ độ (180, 500) của bản 2D).

## 10. Kinh tế xu
- Khởi đầu 50 xu.
- **Chăm sóc:** +1 xu mỗi hành động có EXP (tối đa 30 xu/giờ).
- **Quà đăng nhập hằng ngày:** chuỗi 7 ngày: 10, 15, 20, 25, 30, 40, 60 xu (đứt chuỗi → về ngày 1).
- **Nhiệm vụ hằng ngày:** 3 nhiệm vụ ngẫu nhiên (vd "Tắm cho bé 1 lần", "Giữ Tâm trạng ≥ 70 trong 10 phút"), mỗi cái 10–20 xu.
- **Lên level:** `20 + 5 × L` xu.
- **Mini-game:** 1–15 xu mỗi lượt, tối đa 5 lượt có thưởng mỗi giờ.
- Không có nạp tiền thật, không quảng cáo, **một loại tiền duy nhất** (xu).

## 11. Mini-game
| Key | Tên | Mở | Cách chơi |
|---|---|---|---|
| `bubble_pop` | Bắt bong bóng | L1 | 30 giây chạm vỡ bong bóng xà phòng bay lên; né bong bóng đen |
| `peekaboo` | Ú òa | L6 | bé trốn sau 3 tấm chăn được tráo, đoán đúng chỗ (5 vòng, nhanh dần) |
| `blocks` | Xếp hình | L24 + có `blocks` | thả khối rơi chồng tháp cao nhất có thể |

- **[ĐỀ XUẤT]** Mini-game làm trong cùng cảnh 3D của Phòng chơi (không mở màn riêng 2D). Chi tiết dựng 3D cho mini-game để sau M3D-3; không thuộc phạm vi đợt chuyển 3D đầu tiên.
- **[ĐỀ XUẤT]** Mỗi lượt mini-game tốn Năng lượng −5; Năng lượng < 15 thì bé "buồn ngủ quá" và không chơi (học từ Talking Tom, gắn chơi với nhu cầu ngủ).

## 12. Màn hình, camera và hiển thị
- Khung **dọc (portrait)**; trên PC đặt khung dọc ở giữa, hai bên là nền trang trí (CSS). Không có chế độ ngang.
- **[ĐỀ XUẤT] Tỉ lệ khung 9:16**, đơn vị bố cục UI logic **360×640** (giữ để tái dùng thiết kế HUD); canvas 3D phủ toàn khung, phóng **liên tục** (không còn bội số nguyên), độ phân giải render = kích thước CSS × min(devicePixelRatio, 2), hạ động khi tụt khung hình (xem [docs/TECH_3D.md](docs/TECH_3D.md)).
- **[ĐỀ XUẤT] Camera:** mỗi phòng một camera phối cảnh cố định (FOV dọc 35–40°, nhìn chéo xuống 10–35° tuỳ phòng), không cho người chơi xoay/zoom. Chuyển động camera chỉ dùng cho nhấn mạnh: tiến gần 10% khi bế bé, xoay quanh khi đổi giai đoạn, rung nhẹ khi sấm. Bé luôn nằm trong vùng an toàn giữa khung (y 20–80%), không bị HUD che.
- **[ĐỀ XUẤT] HUD (HTML/CSS):**
  - Trên: Sức khoẻ (trái tim có mức), vòng level với vành EXP, số xu, nút âm thanh, nút đèn (Phòng ngủ).
  - Dưới: 5 nút phòng (Ngủ, Ăn, Tắm, Chơi, Thuốc) + nút Cửa hàng. **Nền mỗi nút dâng như mực nước theo chỉ số gắn với phòng** (§3), đỏ và nảy khi < 30. Chạm nút của phòng đang mở → hiện nhãn % mọi chỉ số 2 giây.
  - Khay vật phẩm của phòng nằm ngay trên hàng nút.
- Nút bấm tối thiểu 44×44 px màn hình thật để dễ chạm trên mobile.
- Trên PC: chuột thay ngón tay; con lăn cuộn khay; phím ←/→ đổi phòng.

## 13. Âm thanh
- SFX và nhạc nền miễn phí bản quyền (CC0), ghi nguồn trong `CREDITS.md`.
- Nút tắt/bật nhạc và âm thanh riêng. Mặc định nhạc 50%.
- **[ĐỀ XUẤT]** Mỗi phản ứng chạm có âm thanh riêng (cười, khúc khích, mếu, bú, nhai, bọt, nước, đèn tắt); nhạc ru khi ngủ. Không nhại giọng qua micro (§16).
- **[ĐỀ XUẤT]** Rung (Vibration API, 10–20 ms) khi chạm bé và khi mua đồ, tắt được trong cài đặt; không có trên iOS Safari thì bỏ qua.

## 14. Lưu game
- Tự lưu vào localStorage mỗi 10 giây và khi đóng tab/ẩn trang.
- Save có `version` để migrate khi đổi cấu trúc.
- Lưu cả `lastSeenAt` để tính bù offline và luật vắng mặt 24 giờ (§3.2).
- **[ĐỀ XUẤT]** Chuyển sang 3D **không đổi cấu trúc save** (logic lõi giữ nguyên) — người chơi bản 2D tiếp tục được. Chỉ tăng `version` nếu thêm trường mới (vd tiến độ hướng dẫn, cài đặt rung).

## 15. Lộ trình (milestone)
| Mốc | Nội dung | Kết quả kiểm | Trạng thái |
|---|---|---|---|
| **M0 — Nền tảng** | bảng màu, mẫu bé, demo khung hình, khởi tạo dự án, CONVENTIONS.md | chủ dự án chọn mẫu bé | xong (2D) |
| **M1 — Vòng lặp lõi (Sơ sinh)** | 6 chỉ số + trạng thái, Phòng ngủ/Bếp/Phòng tắm, tương tác chạm, cửa hàng + vật phẩm L1–10, EXP/level, lưu game + offline, thua cuộc | preview chơi được L1–L10 | logic lõi xong; cảnh 2D sẽ thay bằng 3D |
| **M3D-0 — Thử nghiệm 3D** (LEAD chốt: làm trước M2) | dựng three.js + Vite cạnh code hiện có; mô hình bé sơ sinh thô (blockout) có xương + 3 morph; Phòng ngủ blockout; chạm đầu/bụng; đo fps trên điện thoại thật | 60 fps trên máy tầm trung, chủ dự án duyệt phong cách 3D qua ảnh + link chơi thử | mới |
| **M3D-1 — Lõi 3D Sơ sinh** (trước M2) | bé sơ sinh hoàn chỉnh (trai, gái), 3 phòng (Ngủ, Bếp, Tắm), HUD HTML, cho ăn §8.2, tắm §8.3, ngủ §8.4, tương tác §8.1, cửa hàng §6.1, vật phẩm L1–10 dạng 3D, màn chào/tạo bé/thua | đạt toàn bộ phạm vi M1 ở dạng 3D; bỏ Phaser | mới |
| **M2 — Sự kiện + Nhũ nhi** | hệ thống sự kiện (thời tiết qua cửa sổ 3D), Tủ thuốc, bệnh, Phòng chơi + mini-game 1–2, mô hình Nhũ nhi, quà đăng nhập, nhiệm vụ | preview chơi tới L20 | |
| **M3 — Mầm non + hoàn thiện** | mô hình Mầm non, mini-game 3, ngày hội, âm thanh, cân bằng, tối ưu mobile | bản phát hành | |

## 16. Ngoài phạm vi (bản đầu)
Nhại giọng qua micro; tài khoản/đồng bộ đám mây; nạp tiền thật/quảng cáo; chế độ ngang; nhiều ngôn ngữ (chỉ chuẩn bị sẵn); nuôi nhiều bé cùng lúc; **[ĐỀ XUẤT]** tuỳ biến trang phục/trang trí phòng (cân nhắc sau M3), camera xoay tự do, AR/VR, WebGPU-only.

## 17. Quyết định đã chốt
1. Câu chữ màn thua cuộc: giữ như mục 4.
2. Danh sách vật phẩm (mục 6) và sự kiện (mục 7): duyệt như trên.
3. Nhịp chơi: **chậm kiểu Talking Tom** (tốc độ giảm ở mục 3). Chơi thử thực tế 2026-11-30 xác nhận: ngủ hồi ~1%/phút, các nhu cầu khác gần như không đổi trong một phiên vài phút.
[source: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=b4f4d2db0191806d23dd775d7f1a99c49790c592004762baf4751ce35128a24c]
4. **(2026-11-30, chủ dự án)** Chuyển hẳn sang **3D (three.js)**, bỏ pixel art; phong cách 3D chibi toon pastel (§1, docs/ART_3D.md).
5. **(2026-11-30, chủ dự án)** Thức dậy khi Năng lượng < 30 → bé quấy, Tâm trạng −10; tự thức khi đầy (§8.4).
6. **(2026-11-30, chủ dự án)** Màn tắm 3 bước bọt cục bộ + vòi sen, Vệ sinh theo độ phủ bọt (§8.3.1).
7. **(2026-11-30, chủ dự án)** Vắng > 24 giờ → mọi chỉ số về 0 → chơi lại từ đầu (§3.2).
8. **(2026-11-30, LEAD — chủ dự án uỷ quyền)** Lộ trình: M3D-0 → M3D-1 trước M2 (§15). Lý do: logic lõi M1 đã xong; làm M2 trên Phaser rồi viết lại là lãng phí.
9. **(2026-11-30, chủ dự án)** Công cụ 3D: **Blender điều khiển bằng script Python** (ART_3D §13, cách A) cho mọi tài nguyên, kể cả bé. Chưa dùng AI tạo 3D từ ảnh (cách B); chỉ xét lại nếu bé dựng bằng script không đạt khi duyệt M3D-0.
10. **(2026-11-30, chủ dự án)** Mục tiêu chất lượng: đồ hoạ và tương tác nhân vật **ngang My Talking Tom**; tương tác biến tấu cho em bé (không bạo lực). Chỉ học kỹ thuật và nhịp (docs/PLAYTEST_MY_TALKING_TOM.md, docs/REFERENCE_MTT_VISUALS.md), không sao chép nhân vật, hình ảnh, âm thanh, tên gọi. Phong cách đổi sang **3D mềm**: đổ bóng mượt, không viền, mắt bóng có đốm sáng, rim light, bóng tiếp xúc giả (ART_3D §1). Mô hình vẫn dựng bằng script Blender, nâng cấp kỹ thuật dựng khối hữu cơ (không dùng AI tạo 3D).
11. **(2026-11-30, chủ dự án)** Khung hình phòng chính: sơ sinh ngồi ghế rung nhìn thẳng camera, ~45% chiều cao khung; nằm nôi khi ngủ (§9).
12. **(2026-11-30, chủ dự án)** Không dùng micro / nhại giọng (§16 giữ nguyên).

13. **(2026-12-01, chủ dự án)** Thay mục 9: **không tự dựng mô hình nữa**. Bé tạo bằng dịch vụ AI tạo 3D (Tripo, HD v3.1, texture 2K, ~14k tam giác, auto-rig biped 78 khớp chung cho mọi kiểu); phòng và đồ vật lấy từ thư viện CC0, chỉ tạo bằng Tripo khi không hợp phong cách. Blender chỉ còn dùng để xử lý file (đổi tên/bớt xương, collider `hit_*`, empty, chuẩn hoá kích thước, gắn biểu cảm). Ngân sách có hạn: chọn phương án rẻ mà không giảm nhiều chất lượng.
14. **(2026-12-01, chủ dự án)** Biểu cảm mặt (chớp mắt, cười, khóc…) đổi bằng **texture mắt/miệng** thay cho morph target. Bé chuẩn: `boy-v1`, `girl-v1`; thêm 4 kiểu tóc mỗi giới (§2).

## 18. Câu hỏi còn chờ chủ dự án duyệt
Đã trả lời 2026-11-30: chuyển 3D, phong cách, màn tắm, quy tắc thức dậy, lộ trình, công cụ 3D (xem §17).
1. Thêm **chạm-để-cho-ăn** cạnh kéo thả (§8.2)?
2. Nút phòng kiêm chỉ báo chỉ số, Sức khoẻ hiển thị riêng (§12)?
3. Mini-game tốn Năng lượng −5/lượt (§11)?
4. Các tương tác chạm mới: má, nắm ngón tay, chạm khi ngủ (§8.1); ợ hơi sau bú (§8.2)?
