# Baby Love — Game Design Document

> Trạng thái: **ĐÃ DUYỆT v1.0 (2026-11-27)** [buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=b4f4d2db0191806d23dd775d7f1a99c49790c592004762baf4751ce35128a24c]. Mọi con số là giá trị khởi điểm để cân bằng; trong code chúng nằm ở `src/config/`, không hardcode.
> Nguồn quyết định: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=008fad2d7bb2338be42741bea3e64dc72b6d1b363a10f707ff5f523ca0efb05d

## 1. Tổng quan
- **Thể loại:** nuôi thú ảo (virtual pet) kiểu Talking Tom — nuôi **bé** từ sơ sinh.
- **Nền tảng:** web, responsive mobile + PC. Phaser 3 + TypeScript + Vite, build tĩnh.
- **Phong cách:** pixel art chibi, dễ thương, tươi tắn, pastel 32 màu, viền màu đậm cùng tông (không viền đen).
- **Ngôn ngữ:** tiếng Việt (chuỗi tách riêng để sau thêm ngôn ngữ).
- **Lưu game:** localStorage, không tài khoản, không server.
- **Vòng lặp chính:** xem chỉ số → chăm sóc (cho ăn, tắm, ngủ, chơi, chữa bệnh) → nhận EXP + xu → lên level → mở khoá vật phẩm/sự kiện mới.

## 2. Bắt đầu game
1. Màn chào → **Chơi mới** / **Tiếp tục** (nếu có save).
2. Chọn **bé trai** hoặc **bé gái**, đặt **tên** (1–12 ký tự).
3. Vào Phòng ngủ, hướng dẫn ngắn (chạm bé, mở Bếp, cho bú lần đầu). Bắt đầu với **50 xu** và túi đồ: 3 bình sữa, 3 bỉm, 5 khăn ướt, 2 sữa tắm (chủ dự án duyệt 2026-11-28).

## 3. Chỉ số và trạng thái
Tất cả chỉ số 0–100, khởi đầu 80 (Đề kháng 50).

| Chỉ số | Key | Giảm tự nhiên (online, /giờ) | Tăng bằng |
|---|---|---|---|
| Sức khoẻ | `health` | không tự giảm (xem dưới) | tự hồi, thuốc, ăn uống tốt |
| Đề kháng | `immunity` | −1 | vaccine, vitamin, hoa quả |
| Tâm trạng | `mood` | −5 | chơi, đồ chơi, vuốt ve, cù |
| Độ no | `fullness` | −10 | sữa, bột, cháo, cơm… |
| Vệ sinh | `hygiene` | −6 | tắm, thay bỉm, khăn ướt |
| Năng lượng | `energy` | −8 khi thức, **+25 khi ngủ** | ngủ |

**Sức khoẻ** chịu ảnh hưởng từ các chỉ số khác (mỗi giờ, cộng dồn):
- Độ no = 0 → −10 · Vệ sinh < 20 → −5 · Năng lượng = 0 → −5 · đang Ốm → −6
- Hồi +2 khi không Ốm và Độ no, Vệ sinh, Năng lượng đều ≥ 50.

**Trạng thái** (suy ra từ chỉ số, có thể đồng thời):
- **Đói:** Độ no < 30 → bé mút tay, quấy.
- **Ốm:** do sự kiện/điều kiện (mục 7). Có loại bệnh: *cảm lạnh*, *sốt*, *đau bụng*; mỗi loại chữa bằng thuốc riêng. Ốm thì Tâm trạng giảm ×2 và bé từ chối chơi.
- **Khoẻ mạnh:** không Đói, không Ốm.
- **Tâm trạng hiển thị:** < 30 Buồn · 30–69 Bình thường · ≥ 70 Vui (ảnh hưởng hoạt ảnh idle).

**Offline:** khi mở lại game, tính bù thời gian đã qua (tối đa 72 giờ) với tốc độ giảm **×0.5**, và **mọi chỉ số không xuống dưới 10** trong lúc offline. Tối đa 1 sự kiện được tung khi quay lại.

**Cảnh báo:** chỉ số < 30 → thanh nhấp nháy đỏ; Sức khoẻ < 30 → bé có biểu cảm mệt + banner nhắc.

## 4. Thua cuộc
- Khi **Sức khoẻ < 1** → màn kết thúc, **bắt buộc chơi lại từ đầu**: reset xu, đồ, level, chỉ số. Chỉ giữ **kỷ lục** (level cao nhất, số ngày nuôi).
- Lời thoại màn kết thúc (đề xuất, nhẹ nhàng): *"Bé mệt quá rồi, bác sĩ đã đưa bé đi chăm sóc. Hãy bắt đầu lại hành trình yêu thương nhé!"* — **chủ dự án đã duyệt 2026-11-28**.

## 5. Giai đoạn và level
| Giai đoạn | Key | Level | Ngoại hình / tư thế |
|---|---|---|---|
| Sơ sinh | `newborn` | 1–10 | nằm/được bế, quấn tã |
| Nhũ nhi | `infant` | 11–20 | ngồi, bò, mọc răng |
| Mầm non tập lớn | `toddler` | 21+ (**không giới hạn**) | đứng, đi, nói vài từ |

- EXP cần để lên level L→L+1: `50 + 25 × (L − 1)` (từ level 30 trở đi giữ cố định ở mức level 30 để không quá chậm).
- Không có màn "tốt nghiệp"; level tăng mãi.
- Lên level: +`20 + 5 × L` xu, hiệu ứng pháo giấy, bé vẫy tay. Đổi giai đoạn: cảnh chuyển "Bé đã lớn!" + sprite mới.
- **Mốc kỹ năng** (sự kiện tích cực, hiển thị một lần): L5 biết cười thành tiếng, L11 biết lật/ngồi, L15 biết bò, L21 biết đi, L25 nói "mẹ ơi".

**EXP mỗi hành động:** cho ăn +5 · tắm +8 · thay bỉm +4 · ngủ đủ giấc +10 · chơi đồ chơi +4 · cù/vuốt ve +1 (tối đa 10/giờ) · mini-game +5–15 · chữa khỏi bệnh +10. Hành động khi chỉ số đã đầy (> 90) **không** cho EXP (chống spam).

## 6. Vật phẩm và cửa hàng
- Mua bằng **xu** ở Cửa hàng; nằm trong túi đồ; kéo thả lên bé để dùng.
- **Tiêu hao:** dùng 1 lần. **Bền:** mua 1 lần, dùng mãi (có thời gian hồi).
- Vật phẩm chỉ hiện trong cửa hàng khi đạt level mở khoá (level thấp hơn: hiện ổ khoá + "Mở ở level X").
- Bé **từ chối** đồ ăn khi Độ no > 90 (lắc đầu).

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

## 7. Sự kiện
- Online: cứ **20 phút chơi** tung một lần, xác suất 35% có sự kiện. Offline: tối đa 1 sự kiện khi quay lại.
- Một sự kiện hiện **thông báo + minh hoạ** (cửa sổ mở có hiệu ứng thời tiết), có thời lượng; không chồng 2 sự kiện thời tiết.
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
Thanh chỉ số luôn ở trên, hàng nút phòng ở dưới, xu ở góc. Vuốt ngang hoặc bấm nút để chuyển phòng.

**Tương tác chung với bé (mọi phòng):**
- Chạm đầu → bé cười. Chạm bụng → bé khúc khích (cù). Vuốt qua lại → xoa đầu, bé lim dim.
- Chạm liên tục > 6 lần trong 3 giây → bé khó chịu, mếu (Tâm trạng −2).
- Giữ chạm 2 giây → bế/vỗ về (dỗ nín khóc).
- Bé tự làm hành động ngẫu nhiên khi rảnh (5–12 giây): chớp mắt, ngáp, nhìn quanh, đá chân, vẫy tay.

| Phòng | Key | Hoạt động |
|---|---|---|
| Phòng ngủ | `bedroom` | phòng chính; tắt/bật đèn → bé ngủ (Năng lượng hồi, chỉ số khác giảm ×0.5); ru ngủ (bật nhạc) |
| Bếp | `kitchen` | kéo đồ ăn từ khay vào miệng bé; bé nhai/bú; từ chối khi no |
| Phòng tắm | `bathroom` | kéo bọt/xà phòng chà lên bé (bong bóng), vòi sen tráng, khăn lau; thay bỉm |
| Phòng chơi | `playroom` | đồ chơi bền; cổng vào mini-game |
| Tủ thuốc | `medicine` | thuốc, vaccine; xem bệnh hiện tại |
| Cửa hàng | `shop` | mua vật phẩm theo tab (Ăn, Vệ sinh, Đồ chơi, Thuốc) |

## 9. Hoạt ảnh của bé
Mỗi giai đoạn có **một bộ sprite riêng theo đúng tư thế** (đã chốt [source: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=b9750a41680668cb2008f1ded4560caa15592277e2b828be3a11ee57c78e98ba]):
- **Sơ sinh:** nằm ngửa **trong nôi mây** đặt trên thảm giữa phòng (nhìn chéo từ trên, cùng góc phòng), đầu trên gối, chăn đắp tới ngực, hai tay để ngoài chăn; mặt nhìn thẳng. Sprite 160×160 gồm cả nôi. Phòng tắm: nằm trong chậu tắm. Ngủ: nằm tại chỗ, đèn tối. [source: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=d64b6de22fa88aee13b9c5ae4d6143b74efba76f25c530f81c33ed208971fad4] — `kick` của sơ sinh thay bằng `wave_arms` (quơ tay).
- **Nhũ nhi:** ngồi; `kick` thay bằng `crawl_wiggle` (chồm bò tại chỗ).
- **Mầm non:** đứng (dáng mẫu A hiện tại là gốc cho giai đoạn này).
Mặt, tỉ lệ đầu và phong cách giữ theo mẫu A ở mọi giai đoạn. Khung 160×160 cho mọi tư thế; điểm neo (origin) là giữa đáy khung.
Danh sách hoạt ảnh mỗi bộ:

| Key | Mô tả | Ưu tiên |
|---|---|---|
| `idle_happy` / `idle_normal` / `idle_sad` | thở + chớp mắt, theo Tâm trạng | P0 |
| `blink`, `yawn`, `look_around`, `kick` (hoặc `wave`) | hành động rảnh ngẫu nhiên | P0 |
| `laugh` | chạm đầu / vui | P0 |
| `giggle` | bị cù bụng | P0 |
| `cry` | khóc (đói, sợ, ốm, bị chọc nhiều) | P0 |
| `eat` | bú bình (sơ sinh) / nhai (lớn hơn) | P0 |
| `refuse` | lắc đầu từ chối | P0 |
| `sleep` | ngủ, có "Zzz" | P0 |
| `hungry` | mút tay | P1 |
| `sick` | mặt đỏ, sổ mũi | P1 |
| `bath` | vẫy nước trong chậu | P1 |
| `pet` | lim dim khi được xoa | P1 |
| `celebrate` | lên level | P1 |
| `scared` | sợ sấm | P2 |

**Ngoại hình đã chốt: mẫu A** (chibi, mắt tròn to). Bé gái: tóc mái lượn sóng, 2 túm buộc nơ, nơ hồng đỉnh đầu, mi cong, váy xoè viền ren; bé trai giữ nguyên. Các giai đoạn sau vẽ khi M2/M3.
[source: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=53fcd89c96b1736ede81a02c73330d1a567a9efe2ad2eabb441b0a055459bc31]

## 10. Kinh tế xu
- Khởi đầu 50 xu.
- **Chăm sóc:** +1 xu mỗi hành động có EXP (tối đa 30 xu/giờ).
- **Quà đăng nhập hằng ngày:** chuỗi 7 ngày: 10, 15, 20, 25, 30, 40, 60 xu (đứt chuỗi → về ngày 1).
- **Nhiệm vụ hằng ngày:** 3 nhiệm vụ ngẫu nhiên (vd "Tắm cho bé 1 lần", "Giữ Tâm trạng ≥ 70 trong 10 phút"), mỗi cái 10–20 xu.
- **Lên level:** `20 + 5 × L` xu.
- **Mini-game:** 1–15 xu mỗi lượt, tối đa 5 lượt có thưởng mỗi giờ.
- Không có nạp tiền thật, không quảng cáo.

## 11. Mini-game
| Key | Tên | Mở | Cách chơi |
|---|---|---|---|
| `bubble_pop` | Bắt bong bóng | L1 | 30 giây chạm vỡ bong bóng xà phòng bay lên; né bong bóng đen |
| `peekaboo` | Ú òa | L6 | bé trốn sau 3 tấm chăn được tráo, đoán đúng chỗ (5 vòng, nhanh dần) |
| `blocks` | Xếp hình | L24 + có `blocks` | thả khối rơi chồng tháp cao nhất có thể |

## 12. Màn hình và hiển thị
- Khung **dọc (portrait)**; trên PC đặt khung dọc ở giữa, hai bên là nền trang trí. Không có chế độ ngang.
- Phóng to bằng **bội số nguyên**, nearest-neighbor, `pixelArt: true`.
- **Độ phân giải gốc: 360×640** (dọc). **Sprite bé: khung 160×160** (đã chốt qua demo 48/64/96/128/160). Tile và vật phẩm: 16×16; vật phẩm khi cầm/kéo lên bé có thể vẽ bản 32×32.
- Nút bấm tối thiểu 44×44 px màn hình thật để dễ chạm trên mobile.

## 13. Âm thanh
- SFX và nhạc nền miễn phí bản quyền (CC0), ghi nguồn trong `CREDITS.md`.
- Nút tắt/bật nhạc và âm thanh riêng. Mặc định nhạc 50%.

## 14. Lưu game
- Tự lưu vào localStorage mỗi 10 giây và khi đóng tab/ẩn trang.
- Save có `version` để migrate khi đổi cấu trúc.
- Lưu cả `lastSeenAt` để tính bù offline.

## 15. Lộ trình (milestone)
| Mốc | Nội dung | Kết quả kiểm |
|---|---|---|
| **M0 — Nền tảng** | bảng màu, mẫu bé, demo khung hình, khởi tạo dự án (Vite + Phaser + TS), CONVENTIONS.md | chủ dự án chọn mẫu bé; chốt độ phân giải + size bé |
| **M1 — Vòng lặp lõi (Sơ sinh)** | 6 chỉ số + trạng thái, Phòng ngủ/Bếp/Phòng tắm, tương tác chạm, cửa hàng + vật phẩm L1–10, EXP/level, lưu game + offline, thua cuộc | bản preview chơi được từ L1 đến L10 |
| **M2 — Sự kiện + Nhũ nhi** | hệ thống sự kiện, Tủ thuốc, bệnh, Phòng chơi + mini-game 1–2, giai đoạn Nhũ nhi, quà đăng nhập, nhiệm vụ | preview chơi tới L20 |
| **M3 — Mầm non + hoàn thiện** | giai đoạn Mầm non, mini-game 3, ngày hội, âm thanh, cân bằng, tối ưu mobile | bản phát hành |

## 16. Ngoài phạm vi (bản đầu)
Nhại giọng qua micro; tài khoản/đồng bộ đám mây; nạp tiền thật/quảng cáo; chế độ ngang; nhiều ngôn ngữ (chỉ chuẩn bị sẵn); nuôi nhiều bé cùng lúc.

## 17. Quyết định đã chốt (trước là câu hỏi mở)
1. Câu chữ màn thua cuộc: giữ như mục 4.
2. Danh sách vật phẩm (mục 6) và sự kiện (mục 7): duyệt như trên.
3. Nhịp chơi: **chậm kiểu Talking Tom** (tốc độ giảm ở mục 3).
[source: buzz://message?channel=4caff82c-f9a7-4adf-8976-8aa74f7b268f&id=b4f4d2db0191806d23dd775d7f1a99c49790c592004762baf4751ce35128a24c]
