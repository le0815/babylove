# Báo cáo chơi thử: My Talking Tom (tham khảo cho Baby Love 3D)

> Ngày chơi: 2026-11-30 · Thiết bị: Samsung SM-S731B (Android, 1080×2340) qua adb · Bản game: My Talking Tom 26.5.4 (`com.outfit7.mytalkingtomfree`) · Tom level 3–4.
> Mục đích: hiểu cảm giác và nhịp của **các chức năng chính** (cho ăn, tương tác chạm, tắm/vệ sinh, ngủ, vật phẩm) để thiết kế lại Baby Love ở dạng 3D. Chỉ học **cơ chế**; không sao chép nhân vật, hình ảnh, âm thanh hay tên gọi của game.
> Ảnh trong `docs/playtest/` là ảnh chụp tham khảo **nội bộ**, không đưa vào bản build và không phát hành.

## 1. Tóm tắt nhanh

| Chức năng | Điều Tom làm | Ý nghĩa cho Baby Love |
|---|---|---|
| Khung hình | Dọc, camera **cố định** mỗi phòng, nhân vật 3D ở giữa, chiếm ~40–50% chiều cao | Giữ khung dọc 9:16, camera cố định theo phòng, không cho xoay camera |
| Nhu cầu | 4 thanh (Vui, Ăn, Vệ sinh, Năng lượng) gắn thẳng vào 4 nút phòng ở đáy; nền nút đổi xanh/đỏ, chạm nút hiện % | Gộp HUD: nút phòng = chỉ báo chỉ số; bớt thanh trên đầu |
| Cho ăn | Đồ ăn đặt trên đĩa (băng chuyền ngang); **chạm** món → món bay vào miệng, nhai, +~15% | Chạm để cho ăn (kéo thả vẫn hỗ trợ); món bay theo đường cong vào miệng |
| Tương tác chạm | Mỗi vùng cơ thể một phản ứng; vuốt = vuốt ve; chạm dồn dập → ngã lăn | Hit-zone theo xương; chọc nhiều → bé mếu/khóc (không bạo lực) |
| Tắm | Chà bọt biển → bọt bám **đúng chỗ chà**; vòi sen xuất hiện; giữ vòi sen → nước xả bọt | Bọt cục bộ theo vị trí chà + xả nước bằng nhấn giữ là cốt lõi màn tắm 3D |
| Ngủ | Tắt đèn → phòng tối, nhân vật lim dim rồi ngủ, "Zzz", HUD ẩn bớt; Năng lượng thấp thì **không bật đèn dậy được** | Thêm ngưỡng thức dậy; ẩn HUD khi ngủ |
| Vật phẩm | Tủ lạnh mở kệ hàng theo danh mục (màu nền riêng), mua xong món xuất hiện ngay trên đĩa | Cửa hàng theo danh mục, mua trong ngữ cảnh phòng |

## 2. Quan sát chi tiết

### 2.1 Bố cục màn hình và HUD
- Trên: vòng level (vành tròn tiến độ EXP quanh số level), 2 loại tiền (kim cương, xu), cột nút phụ bên phải (quảng cáo, rương, bỏ quảng cáo).
- Dưới: 5 nút tròn lớn — Cửa hàng, **Vui** (phòng khách), **Ăn** (bếp), **Vệ sinh** (phòng tắm), **Năng lượng** (phòng ngủ). Phần nền màu của nút dâng lên như mực nước theo % chỉ số (xanh lá khi cao, đỏ khi thấp). Chạm nút đang mở → hiện nhãn % của cả 4 chỉ số trong ~2 giây.
- Đổi phòng là cắt cảnh tức thì; mỗi phòng có camera, ánh sáng, đạo cụ riêng; nhân vật đổi tư thế theo phòng (bếp: ngồi sau bàn, chỉ thấy nửa thân; phòng tắm/khách: đứng toàn thân; phòng ngủ: nằm trong chăn).
- Có badge đỏ số lượng (vd 7 món mới trong tủ đồ) để kéo người chơi vào cửa hàng.

### 2.2 Cho ăn (ảnh: `playtest/mtt_feed.jpg`, `playtest/mtt_food_shop.jpg`)
- 3 đĩa trên bàn, **vuốt ngang để cuộn** danh sách món đang có; số lượng sở hữu nằm dưới đĩa.
- **Chạm** vào món → món bay lên miệng → Tom nhai, nheo mắt sung sướng. Ăn tăng 74%→89% (khoai tây) và 84%→99% (dưa chuột): ~+15 mỗi món rẻ.
- Hết món → đĩa hiện nút "+" dẫn thẳng tới kệ hàng.
- Tủ lạnh = cửa hàng đồ ăn, chia trang theo danh mục: Thuốc (potion), Bữa sáng, Hoa quả, Rau củ… mỗi trang một màu nền. Giá 1–2 xu cho món thường, 4 kim cương cho món "đặc biệt". Mua xong món vào đĩa ngay, không cần thao tác thêm.
- Có thuốc giảm mỡ (Fat Burner) → ăn quá nhiều làm nhân vật **béo ra**. Có thuốc gây đói và thuốc bỏ qua giấc ngủ.

### 2.3 Tương tác chạm (ảnh: `playtest/mtt_touch_zones.jpg`, `playtest/mtt_poke_spam.jpg`)
| Thao tác | Phản ứng quan sát được |
|---|---|
| Chạm đầu | chớp mắt / nhìn lên |
| Chạm bụng | co người, ôm bụng |
| Chạm chân | nhảy lên, giơ nắm tay khó chịu |
| Vuốt ngang qua mặt | đầu bị "tát" lệch sang bên, má biến dạng, há miệng |
| Vuốt dọc qua đầu | đầu bị ép xuống |
| Vuốt chậm trên người | **vuốt ve**: nhắm mắt khoan khoái; Vui +1% |
| Chạm dồn dập (~8 lần/2 giây) | bị "hạ đo ván", ngã ngửa ra sàn rồi tự đứng dậy |
| Rảnh | ngáp (khi mệt), vẫy tay, nhìn quanh |
| Chạm lúc đang ngủ | mở mắt nhìn khó chịu rồi ngủ tiếp |

Phản ứng có **biến dạng mềm** (squash & stretch) ở đầu/má — đây là cái làm 3D "sống" hơn 2D.

### 2.4 Tắm và vệ sinh (ảnh: `playtest/mtt_bath.jpg`)
- Phòng tắm: bồn cầu, bồn tắm, xô có bọt biển, nhân vật đứng toàn thân trên thảm.
- Khi Vệ sinh còn cao (95–97%), chạm bồn cầu/bồn tắm **không có phản hồi** — chúng chỉ kích hoạt khi có nhu cầu.
- Kéo bọt biển chà lên người → **bọt trắng bám đúng vị trí chà**, nhân vật nhắm mắt thích thú; ngay sau đó **vòi sen hạ xuống từ trần**.
- **Nhấn giữ** vòi sen → nước chảy đến khi thả tay; bọt tan dần. Vòi sen không kéo đi được.

### 2.5 Ngủ (ảnh: `playtest/mtt_sleep.jpg`)
- Phòng ngủ ban ngày: nhân vật nằm trong chăn, mắt mở, đèn ngủ sáng.
- Chạm đèn → phòng tối dần, nhân vật lim dim → quay đầu ngủ, "Zzz"; HUD trên (level, tiền) ẩn đi, chỉ giữ hàng nút đáy.
- Hồi Năng lượng đo được **~+1%/phút** (88→89% sau 60 giây); các chỉ số khác gần như đứng yên trong lúc ngủ.
- Năng lượng 4%: bật đèn **không đánh thức** được; muốn dậy sớm phải dùng "thuốc năng lượng". Năng lượng 89%: bật đèn → mắt mở, cười.
- Mini-game bị chặn khi quá mệt ("quá mệt để chơi").

### 2.6 Vật phẩm và tuỳ biến (ảnh: `playtest/mtt_wardrobe.jpg`)
- Tủ đồ: 5 ô quanh nhân vật (mắt, áo, mũ, kính, lông). Chọn ô → món được **mặc thử ngay trên mô hình 3D**, mũi tên trái/phải duyệt món, giá xu, nhãn NEW.
- Tuỳ biến là động lực tiêu xu chính ngoài đồ ăn.

### 2.7 Thứ KHÔNG học theo
- Quảng cáo xen kẽ mỗi lần đổi phòng, quảng cáo chơi thử, banner, quảng cáo mở thẳng app khác (Shopee, Play Store) — gây gián đoạn nặng trong 30 phút chơi thử. Baby Love giữ nguyên chủ trương **không quảng cáo, không nạp tiền** (GDD §10).
- Hai loại tiền (xu + kim cương trả phí) và vật phẩm chỉ mua bằng tiền thật (vd thuốc lớn ngay).
- Thuốc "bỏ qua giấc ngủ" và tương tác bạo lực vui (tát, hạ đo ván) — không hợp với chủ đề chăm em bé.

## 3. Đề xuất áp dụng (đã đưa vào GDD v2.0)
1. Camera cố định theo phòng, tư thế bé theo phòng (§8, §12 GDD).
2. Nút phòng kiêm chỉ báo chỉ số, chạm để xem % (§12).
3. Chạm-để-cho-ăn + món bay vào miệng; băng chuyền khay đồ ăn (§8.2).
4. Hit-zone theo xương: đầu, má, bụng, tay, chân; vuốt ve; chọc dồn dập → mếu → khóc (§8.1).
5. Màn tắm: chà tạo bọt cục bộ → giữ vòi sen xả → Vệ sinh tăng theo lượng bọt được xả (§8.3).
6. Ngủ: tắt đèn, chuyển cảnh tối, ẩn HUD, ngưỡng thức dậy (§8.4).
7. Squash & stretch và biểu cảm khuôn mặt bằng morph target (§9).

## 4. Nguồn tham khảo bên ngoài
- My Talking Tom (Wikipedia): https://en.wikipedia.org/wiki/My_Talking_Tom
- Hướng dẫn My Talking Tom Friends (LevelWinner): https://www.levelwinner.com/my-talking-tom-friends-beginners-guide-tips-tricks-and-strategies-to-keep-your-adorable-pets-happy-and-healthy/
- Mẹo My Talking Tom 2 (TalkAndroid): https://www.talkandroid.com/4687-how-to-play-my-talking-tom-2-walkthrough-tips-hints/
- Cập nhật phòng tắm tương tác (Pocket Gamer): https://www.pocketgamer.com/my-talking-tom-friends/second-floor-update
