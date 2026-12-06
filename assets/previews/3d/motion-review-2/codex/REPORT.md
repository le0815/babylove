# Baby Love · QA chuyển động lần 2

**CHƯA ĐẠT yêu cầu “bé sống” ở mức game nuôi thú ảo hàng đầu trên mobile.** Lỗi bẻ đầu/chân khi chạm thân ở Nhà không tái hiện. Bé đã có nhiều tư thế tay. Điểm chặn nghiệm thu là quan hệ giữa thao tác và cơ thể bé. Ở Nhà, chạm chân kích hoạt `kick` nhưng chân đứng yên. Trên bàn thay tã, chạm trúng từng vùng vẫn không có phản ứng riêng. Khi kéo ngón tay từ trái sang phải, hướng mắt không cho người chơi biết bé đang nhìn đâu. [Chạm chân ở Nhà](sample-home-foot.jpg) · [Chạm trên bàn thay tã](index-sample-changing0.jpg) · [Nhìn theo ở Nhà](sample-home-look.jpg)

## Bốn lỗi chủ dự án yêu cầu kiểm lại

| Phàn nàn | Phán quyết | Bằng chứng |
|---|---|---|
| (a) Ngủ mà tay giơ lên | **ĐÃ HẾT** ở tư thế nghỉ. | Bản nền đặt hai bàn tay lên hai bên ngực/bụng. Ở bản B và C, một tay nghỉ trên người, tay phải rời bụng để xuống nệm cạnh sườn hoặc gần vai. Trong lúc chuyển, tay có đi qua không trung. Ở pha giữ, khoảng hở bé nhất giữa da bàn tay phải và cao độ nệm ở 3,2 s lần lượt khoảng 0,6 và 3,7 mm. Bản C còn hơi hở, không có dáng treo cả hai tay trước ngực như lỗi cũ. [Nền](detail-sleep_idle.jpg) · [B](detail-sleep_idle_b.jpg) · [C](detail-sleep_idle_c.jpg) |
| (b) Mọi màn đều chìa tay ra trước | **ĐÃ HẾT** | Góc nghiêng cho thấy tay Nhà buông dọc đùi. Khi nằm thức tay mở cạnh hông, khi ngủ tay thu về. Riêng bếp vẫn có dáng hai khuỷu co, cẳng tay lơ lửng cạnh khay. [Nhà](oblique-home.jpg) · [Bàn thay](oblique-changing.jpg) · [Bếp](detail-highchair_idle_d.jpg) |
| (c) Nhà chạm thân thì đầu/chân bẻ gãy | **ĐÃ HẾT** trong các lượt tái kiểm. | Tách riêng ngực và bụng, xác nhận trúng collider tương ứng và vào giggle. Từ trước chạm qua 33, 67, 100, 400 đến 1.500 ms, đường cổ, hai gối và hướng bàn chân giữ liên tục. Đổi lại, bé hầu như không co người khi bị cù. [Ngực](sample-home-chest.jpg) · [Bụng](sample-home-belly.jpg) |
| (d) Tay lúc nào cũng cố định một góc | **ĐÃ HẾT** về biên độ và số tư thế. | Cùng một màn Nhà có tay buông, một tay co rồi vươn, hai tay cùng nâng. Ở chậu có pha nâng cả hai bàn tay trước ngực. Hạn chế còn thấy là giữ tư thế lâu và nhiều động tác kết thúc mà không chạm được đích. [Bốn clip Nhà](index-home.jpg) · [Ba clip chậu](index-tub.jpg) |

Đối chiếu riêng (a) bằng lưới đã biến dạng trong game. Ở pha khoảng 3,3 s của clip nền, độ hở đứng nhỏ nhất giữa các đỉnh bàn tay/ngón và mặt áo bên dưới là **0,85 mm bên trái, 1,63 mm bên phải**. Phép đo dùng các tam giác do xương thân chi phối và các đỉnh do xương bàn tay/ngón chi phối mạnh nhất. Đây là khoảng cách cục bộ, không phải toàn bộ lòng bàn tay áp sát. Với B/C, đo thêm cao độ mặt nệm dưới vùng tay và đỉnh tay thấp nhất ở 3,2 s. [Số đo thân](sleep-contact.json) · [Mẫu B](frames/detail-sleep_idle_b/log.json) · [Mẫu C](frames/detail-sleep_idle_c/log.json)

## Kết quả theo từng clip

Thang điểm theo trải nghiệm ở kích thước chơi. **1** là thiếu hoặc sai hành vi, **2** là có tín hiệu nhưng khó đọc, **3** là đọc được hành vi còn thiếu sức nặng hoặc tiếp xúc, **4** là tự nhiên và rõ trong ngữ cảnh, **5** là đạt chuẩn tham chiếu cả về diễn xuất và tiếp xúc. Nhấp tên clip để xem dải 10 khung cắt quanh bé. Nhãn giây là thời gian thực trong clip, quay về gần 0 ở vòng mới.

| Màn | Clip và dải ảnh | /5 | Nhận xét tại góc game |
|---|---|---:|---|
| Nhà | [stand_idle](home-stand_idle.jpg) | 3 | Vai và hai tay nhún nhỏ, lòng bàn chân ổn định. Mắt và nét cười giữ nguyên trong phần lớn chu kỳ. |
| Nhà | [stand_idle_b](home-stand_idle_b.jpg) | 3 | Hai tay dịch ra hai bên khác nhịp, nhưng ở kích thước chơi khá giống bản nền. |
| Nhà | [stand_idle_c](home-stand_idle_c.jpg) | 3 | Một tay co trước ngực, đầu quay theo hướng tay. Đoạn giang hai tay cuối lượt có chồng phản ứng tự phát `wave_arms`. |
| Nhà | [stand_idle_d](home-stand_idle_d.jpg) | 4 | Từ hai tay buông đến hai nắm tay ngang ngực rồi hạ xuống. Tư thế “đòi bế” đọc được ngay, mặt vẫn ít thay đổi. |
| Bếp | [highchair_idle](kitchen-highchair_idle.jpg) | 2 | Hai tay giữ hai bên mép khay, gần như không có thay đổi áp lực lên mặt khay. |
| Bếp | [highchair_idle_b](kitchen-highchair_idle_b.jpg) | 3 | Có nhấc và hạ tay, nhưng nhịp vỗ và thời điểm chạm khay khó đọc trực diện. [Góc ngang](detail-highchair_idle_b.jpg) |
| Bếp | [highchair_idle_c](kitchen-highchair_idle_c.jpg) | 3 | Đầu quay và một bàn tay vươn lệch bên. Vai và mắt chưa cùng dẫn hướng về đích. |
| Bếp | [highchair_idle_d](kitchen-highchair_idle_d.jpg) | 2 | Bé cúi nhìn, bàn tay đi trước–sau trong vùng mép khay. Từ trước, cúi đầu dễ thấy hơn động tác xoa. [Góc ngang](detail-highchair_idle_d.jpg) |
| Chậu | [tub_idle](tub-tub_idle.jpg) | 2 | Hai lòng bàn tay mở hai bên, có đung đưa nhẹ. Bóng dáng gần như đứng trong nước. |
| Chậu | [tub_idle_b](tub-tub_idle_b.jpg) | 3 | Có nhấc rồi hạ hai tay lệch nhịp, nước chưa cho thấy điểm bàn tay đập xuống. [Góc ngang](detail-tub_idle_b.jpg) |
| Chậu | [tub_idle_c](tub-tub_idle_c.jpg) | 3 | Hai bàn tay nâng rõ lên trước ngực rồi hạ, nhưng hướng mắt không làm rõ bé đang khám phá bàn tay. |
| Bàn thay tã | [lie_idle](changing-lie_idle.jpg) | 2 | Nằm ngửa, tay mở sát hai sườn. Chuyển động nền quá nhỏ để đọc nhịp thở qua áo ở cỡ chơi. |
| Bàn thay tã | [lie_idle_b](changing-lie_idle_b.jpg) | 3 | Hai tay đưa ra, thu về, lệch nhau nhẹ. Nhịp mềm hơn bản nền nhưng chân ít tham gia. |
| Bàn thay tã | [lie_idle_c](changing-lie_idle_c.jpg) | 3 | Hai cẳng chân co và tay đổi hướng bất đối xứng. Khoảng cách tay–chân còn lớn, ý định chạm chân chưa rõ. |
| Bàn thay tã | [lie_idle_d](changing-lie_idle_d.jpg) | 3 | Một tay đi từ sườn đến gần má rồi dừng, tay kia nghỉ. Mặt không đáp lại khi tay đến. |
| Ngủ, bật đèn | [lie_idle](light-lie_idle.jpg) | 2 | Tay xuôi hai bên, áo có nhịp rất nhẹ. Họa tiết nệm khiến biên độ nhỏ càng khó thấy. |
| Ngủ, bật đèn | [lie_idle_b](light-lie_idle_b.jpg) | 3 | Hai tay đung đưa không hoàn toàn đồng bộ, chân nhúc nhích. Mắt giữ một hướng. |
| Ngủ, bật đèn | [lie_idle_c](light-lie_idle_c.jpg) | 3 | Tay với xuống và gối co lệch nhịp, bàn tay chưa gặp bàn chân ở pha vươn. |
| Ngủ, bật đèn | [lie_idle_d](light-lie_idle_d.jpg) | 3 | Một tay lên gần tai, giữ rồi hạ. Có điểm đến rõ nhưng thời gian giữ khá tĩnh. |
| Ngủ, tắt đèn | [sleep_idle](dark-sleep_idle.jpg) | 4 | Hai mắt nhắm, tay khép trên thân và lên xuống nhẹ theo bụng. Đầu ngón tiếp cận áo, khuỷu vẫn hơi cứng. |
| Ngủ, tắt đèn | [sleep_idle_b](dark-sleep_idle_b.jpg) | 4 | Một tay chậm rãi rời bụng rồi nghỉ bên hông trên nệm, tay kia ở lại. Đọc được thay đổi điểm tựa. |
| Ngủ, tắt đèn | [sleep_idle_c](dark-sleep_idle_c.jpg) | 3 | Một tay trượt lên gần vai, mặt quay nhẹ. Ở pha giữ, tay sát nệm nhưng có khe nhỏ, góc chính dễ hiểu nhầm là tay giơ. |

## Chuột thật và phản ứng theo vùng

Mỗi ô điểm dẫn tới ảnh trước chạm và chuỗi 0, 33, 67, 100, 150, 250, 400, 600, 850, 1.100, 1.500 ms của vòng cập nhật game. Với giữ, có thêm các mốc đến 2.350 ms. Hai lượt chạy dùng chuột Playwright thật qua trình duyệt. Lượt lấy mẫu chính xác khóa clip nền và bước đồng hồ để không bỏ sót 100 ms đầu. Lượt chạy tự do lưu cả thời gian khung thực tế. Với chạm nhanh, mốc 0 ở lượt bước đồng hồ là sau khi nhả chuột.

| Thao tác | Nhà · /5 | Bàn thay tã · /5 | Điều thấy trên ảnh |
|---|---|---|---|
| Đầu | [2 · laugh](sample-home-head.jpg) | [1](sample-changing-head.jpg) | Nhà có sao quanh tóc, miệng chưa bật cười. Bàn thay tã giữ nguyên nét mặt. |
| Má | [2 · giggle](sample-home-cheek.jpg) | [1](sample-changing-cheek.jpg) | Tim mọc đúng bên má ở Nhà, đường má không nhún rõ. Ở bàn thay tã bộ nhận chạm ghi đúng má. |
| Ngực | [2 · giggle](sample-home-chest.jpg) | [1](sample-changing-chest.jpg) | Tim xuất hiện giữa áo, đầu và chân giữ trục. Ở bàn thay tã chỉ còn idle. |
| Bụng | [2 · giggle](sample-home-belly.jpg) | [1](sample-changing-belly.jpg) | Phản hồi ở Nhà gần giống ngực, thiếu động tác co bụng vì nhột. Bàn thay tã không đáp lại. |
| Bàn tay | [3 · grasp](sample-home-hand.jpg) | [1](sample-changing-hand.jpg) | Ở Nhà có nhấc tay, khép ngón và đạo cụ “ngón người chơi” dài màu da lộ như que. Ở bàn thay tã bàn tay không nắm. |
| Bàn chân | [1 · kick](sample-home-foot.jpg) | [1](sample-changing-foot.jpg) | Ở Nhà nhận đúng chân, nhãn kick có ngay nhưng hai bàn chân vẫn ở sàn trong pha kick. Cuối dải là idle/phản ứng khác. Ở bàn thay tã cũng không đá. |
| Vuốt đầu | [2 · pet](sample-home-stroke.jpg) | [1](sample-changing-stroke.jpg) | Ở Nhà có tim dọc đường vuốt, không thấy bé nghiêng vào tay. Trên bàn thay tã nhận stroke, mặt không đổi. |
| Giữ má 2 s | [2 · soothe](sample-home-hold.jpg) | [1](sample-changing-hold.jpg) | Đúng 2.000 ms ở Nhà chuyển sang dỗ và có tim, vai và mặt vẫn gần tư thế cũ. Ở bàn thay tã nhận hold nhưng không dỗ. |
| 8 lần chạm bụng | [2 · refuse → cry](sample-home-spam.jpg) | [1](sample-changing-spam.jpg) | Nhà chuyển từ tim sang nước mắt, miệng vẫn mang nét cười. Bàn thay tã nhận spam, không phản ứng. |
| Giữ và đưa ngón qua lại | [1](sample-home-look.jpg) | [2](sample-changing-look.jpg) | Nhà không bám ngón. Ở bàn thay tã đầu thay đổi rất ít, mắt không xoay đọc được dù ngón đã đổi bên. |

**Ngưỡng ≤100 ms chưa đạt cho phản ứng thấy được của nhân vật.** Ở Nhà, logic đã nhận `laugh/giggle/grasp/kick` tại mốc 0 của lượt bước đồng hồ. Sao hoặc tim xuất hiện sớm, song đến 100 ms người xem vẫn khó chỉ ra bé cười, nhột hay đá bằng phần cơ thể tương ứng. Ở bàn thay tã các chạm trên không khởi động phản ứng trong cả 1,5 s. Lượt chạy tự do ở Nhà lấy được khung có nhãn giggle lúc 28 ms sau nhấn má, 97 ms sau nhấn ngực, nhưng khung đầu ghi được sau nhấn bụng ở 296 ms. Đây là mốc lấy mẫu RAF khi dùng SwiftShader và đọc ảnh. Không thể suy ra độ trễ từ tay đến điểm ảnh trên điện thoại thật từ những con số này. [Má](home-cheek.jpg) · [Ngực](home-chest.jpg) · [Bụng](home-belly.jpg)

## Đồ dùng và chuyển đèn

| Tình huống | /5 | Kết quả và ảnh |
|---|---:|---|
| Bình sữa tại bếp | 3 | Đầu ti đến vùng môi sau khoảng 400 ms rồi giữ ở đó. Không thấy hàm hoặc môi mút, hai tay không đỡ bình. [Chuỗi](milk_bottle.jpg) · [Cận tiếp xúc](care-detail.jpg) |
| Núm ti tại Nhà | 3 | Vành núm che đúng vùng miệng khi đến và đi theo đầu. Mặt gần như bất động trong pha dỗ. [Chuỗi](pacifier.jpg) · [Cận tiếp xúc](care-detail.jpg) |
| Lục lạc tại Nhà | 2 | Đồ chơi đến cạnh bàn tay, trục cán còn nằm chéo ngoài các ngón. Đến khi cánh tay vung rõ thì đồ đã thu nhỏ gần hết. [Chuỗi](rattle.jpg) · [Mốc 350–600 ms](care-detail.jpg) |
| Chà bằng bông tắm | 3 | Chà thật đạt 50% vùng và 4 cụm bọt. Bọt xuất hiện trên thân, tay và cả trên mắt. Biểu tượng bông đi theo con trỏ, không thấy bé né hoặc chớp mắt. [Chuỗi bọt](sponge.jpg) · [Bông trên ngực lúc giữ chuột](sponge-held.jpg) · [Sau khi chà](sponge-contact.jpg) |
| Giữ và kéo vòi sen | 3 | Có tia nước, bọt tan hết, vệ sinh từ xấp xỉ 20 lên 40 sau khi xả. Bé giữ nét mặt, kể cả khi vòi đi qua gần đầu. [Chuỗi](shower.jpg) · [Đang xả](shower-running.jpg) |
| Thay bỉm | 2 | Hoàn thành cả bỏ và kéo bỉm mới, vệ sinh từ 20 lên 55. Bỉm cũ trông như miếng phẳng trước háng. Sau thay chỉ thấy áo liền thân. Ở ảnh nhận thưởng, hai cẳng tay khuất sau đầu/vai khi vẫy. [Bỏ](diaper-remove.jpg) · [Kéo mới](diaper-replace.jpg) · [Sau thay](diaper-end.jpg) |
| Tắt đèn | 3 | Tay chuyển về tư thế ngủ và ánh sáng hạ dần. Hai mắt đổi từ mở sang nhắm trong khoảng giữa ảnh 100 và 150 ms, không thấy mí đi xuống. [Tắt đèn](lamp-off.jpg) |
| Bật đèn | 3 | Tay mở ra và hạ về hai bên, phòng sáng lại. Mắt mở trong một bước tương tự. [Bật đèn](lamp-on.jpg) |

## Khớp, điểm tựa và chuyển clip

- **Vai, nách và khuỷu.** Tay buông ở Nhà có đường vai liền với cánh tay. Ở bếp và chậu, khuỷu khi co thành một khối tròn, khó phân biệt cẳng tay với bắp tay ở góc trước. Góc nghiêng cho thấy khoảng trống giữa cẳng tay và khay trong các pha đáng lẽ xoa/vỗ. Không thấy gai lưới hay da kéo thành dải dài trong các mẫu. Dấu hiệu rõ nhất cần tái kiểm bằng góc thứ hai là cẳng tay biến khỏi đường bao sau khi thay bỉm và bé vẫy. Một ảnh từ trên chưa phân biệt được che khuất với xuyên đầu/nệm. [Góc nghiêng bếp](detail-highchair_idle_d.jpg) · [Chậu](detail-tub_idle_b.jpg) · [Sau thay bỉm](diaper-end.jpg)
- **Háng, đùi, chân.** Mép áo ở háng vẫn liền khi bé nằm co chân. Hai chân ít thay đổi ở ghế và chìm một phần dưới nước trong chậu, nên góc game không phơi toàn bộ nếp háng. Ở Nhà, quỹ đạo ngang tâm collider của từng bàn chân dao động không quá khoảng 0,3 px trong mỗi dải idle đã chụp. Chưa thấy trượt ngang trên thảm hoặc đổi chỗ chân đột ngột. Đó là số đo hình chiếu tâm bàn chân, không chứng minh mọi đỉnh đế chân luôn tiếp sàn. [Nhà](index-home.jpg) · [Nằm co chân nhìn nghiêng](oblique-changing.jpg)
- **Ngực, khay, chậu, nệm.** Tay ngủ có điểm tựa kiểm được. Ở bếp/chậu, lỗi dễ thấy hơn là động tác hụt mặt tiếp xúc. Không thấy bàn tay đi xuyên thành chậu trong các pha đã xem. Bọt nổi trên da và nước xả hoạt động, nhưng vỗ tay trong idle chưa tạo một điểm nước bắn tương ứng. [Cận các điểm tiếp xúc](index-detail.jpg) · [Đang xả nước](shower-running.jpg)
- **Thở và ánh nhìn.** Nhịp nâng/hạ nhẹ đọc được ở tay và áo khi ngủ. Ở tư thế nằm thức, biên độ bị chìm vào hình áo, không đủ giúp bé trông tỉnh táo. Di ngón qua hai phía khi đang nhấn không tạo được chuyển động đồng tử rõ. Cần phân biệt cái quay đầu có sẵn trong clip nhìn tay với việc bé chủ động bám theo người chơi. [Ngủ](detail-sleep_idle.jpg) · [Nhìn theo ở bàn thay tã](sample-changing-look.jpg)
- **Lặp và đổi clip.** Dải từng clip có ảnh ở hai phía của lần lặp. Đã mở khóa idle và ghi một lần bộ trộn tự đổi clip ở mỗi bối cảnh, lấy 13 khung cách nhau khoảng 34 ms quanh ranh giới. Nhà → C, bếp → C, chậu → C, bàn thay → B, ngủ sáng → C, ngủ tối → C, đều từ clip nền tương ứng. Không thấy bật tay, đổi vị trí chân hay nhảy đầu ở sáu lần này. Giật hình khi đọc ảnh bằng SwiftShader không đủ để quy lỗi cho nội suy clip. Chuyển đèn có bước đổi hình mắt nhìn thấy được. [Sáu lần chuyển](index-blend.jpg) · [Tắt](lamp-off.jpg) · [Bật](lamp-on.jpg)

## Nguyên nhân và thứ tự xử lý

1. **Cho bé thực sự phản ứng ở mọi màn có thể chạm.** Trong `src/main.ts` quanh dòng 1002, sự kiện ngoài Nhà thoát sớm, trừ giữ để dỗ khi đang khóc ở màn ngủ. Phù hợp với kết quả bàn thay tã nhận đúng đích nhưng không phát phản ứng. Cho chạm thường đi qua bộ phản ứng nếu dụng cụ chăm sóc chưa nhận sự kiện. Tách các động tác theo tư thế đứng/ngồi/nằm. Để cù bụng, thêm co thân nhỏ và phản động ở chân với giới hạn góc theo tư thế. Để đá chân khi đứng, chuyển trọng lượng sang chân còn lại trước khi nhấc.
2. **Bổ sung khả năng diễn mặt và nhìn theo cho đúng model đang chạy.** GLB Tripo được thử có một mesh, không có morph target trong primitive. Bộ điều khiển có gọi các biểu cảm cười, má, mí, mút nhưng model không có hình biến dạng tương ứng. Tại Nhà, nhánh Tripo bỏ qua phần chuyển động dự phòng của cơ thể và phần gaze trong vòng cập nhật chính. Nhánh pose nằm/ngồi có gọi gaze, nhưng giới hạn quay đầu là 2,4° ngang và 1,6° dọc. Thiết lập gaze Tripo thoát trước bước dựng hệ trục xoay riêng cho mắt. Các đường chạy này giải thích vì sao hạt hiệu ứng rõ hơn cười/đá và vì sao nhìn theo rất yếu. Dựng mí, mắt, má, môi/hàm có thể điều khiển riêng, hoặc bộ hình mặt trung gian thích hợp cho máy yếu. Đo lại bằng chuyển động trên mặt/cơ thể, từ chạm đến khung đầu có thay đổi. Xem `src/game/baby/BabyController.ts`, `src/config/character.ts` và `public/assets/3d/char_baby_boy_newborn_tripo_v1.glb`.
3. **Đặt đích tiếp xúc theo đạo cụ và sửa các clip tại đích.** Với tay vỗ/xoa, lấy mặt khay hoặc mặt nước thực trong phòng, đặt lòng bàn tay theo pháp tuyến và cho cổ tay dừng ngắn tại điểm chạm. Với lục lạc, căn cán theo trục nắm và giữ qua ít nhất một lần rung. Với bình và núm, đồng bộ động tác hàm với thời gian giữ. Bỉm cần quấn theo hai hông và có trạng thái nhìn thấy sau thay. `CareProps.ts` đang đặt đồ theo anchor và định hướng dựa vào camera, đồ không phải loại ngậm có thời gian giữ bằng 0. Bỉm cũ được đặt từ tâm bụng với độ lệch theo camera. Đây là những điểm sửa cụ thể trước khi chỉnh skin weight diện rộng.
4. **Sửa khớp theo tư thế cực trị đã tái hiện.** Kiểm vai–nách khi vẫy trong tư thế nằm và mặt trong khuỷu khi áp tay vào khay, từ trước và ngang. Nếu hình thể vẫn mất thể tích sau khi chỉnh đường đi của xương, sơn lại weight cục bộ hoặc thêm corrective shape tại góc đó. Bộ ảnh không đủ căn cứ để quy toàn bộ lỗi cho skin weight. Giữ kiểm thử hồi quy chạm ngực/bụng ở Nhà và kiểm khoảng cách tay ngủ sau mỗi lần sửa rig.

## Phạm vi và cách đọc bằng chứng

- Worktree `feat/four-screens` tại `3498140`. Vite cổng 4181, Google Chrome 158 headless với SwiftShader, viewport 390×844, DPR 1. Canvas game thực khoảng 390×693 trong viewport. Nạp fixture v4 vào `babylove.save`, tiếp tục game và nhận quà. Điểm số dựa trên ảnh mới của lần này.
- Các dải clip và phản ứng ghép từ canvas game, giữ cùng vùng cắt trong từng dải. Các ảnh bông, vòi và bỉm chụp thêm cả giao diện. `frames/<tên dải>/log.json` lưu tên clip, pha, số khung, trạng thái phản ứng, collider và trạng thái vệ sinh cùng từng khung gốc. Tên clip đang khóa vẫn cho phép phản ứng tự phát ở Nhà. Lượt tự do và lượt lấy mẫu theo đồng hồ được giữ riêng.
- Góc nghiêng có hai nguồn. Các dải `oblique-*` và `detail-*` dùng camera QA tạm trong bộ nhớ để vẽ lại đúng phòng/clip đang chạy. Song nôi che một phần ở góc ngang, nên phép đo bằng lưới bổ sung cho kết luận về nệm. Góc `?review=1` dùng ghế và clip trình diễn riêng, chỉ để soi thêm hình khớp/nắm tay. [Sáu góc nghiêng trong game](index-oblique.jpg) · [Camera review](index-side.jpg)
- Điểm là đánh giá hình ảnh trên cấu hình được yêu cầu. Tần số hiển thị, độ trễ đầu vào tới màn hình và rung trên điện thoại thật chưa được đo. Các kết luận về xuyên lưới chỉ áp dụng cho tư thế, vùng đo và góc nhìn nêu trên.
