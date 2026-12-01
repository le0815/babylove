# Ghi chú tham khảo: đồ hoạ và cảm giác nhân vật của My Talking Tom (cho Baby Love 3D)

> Ngày quan sát: 2026-11-30 · Thiết bị: Samsung SM-S731B (1080×2340) qua adb · `com.outfit7.mytalkingtomfree` · Tom level 4–6.
> **Tài liệu nội bộ.** Chỉ ghi lại **kỹ thuật dựng hình và nhịp/timing tương tác** để Baby Love đạt độ "sống" tương đương. Không sao chép nhân vật, mô hình, texture, âm thanh, tên gọi hay bố cục cụ thể của game. Mọi thứ trong "Áp dụng cho Baby Love" là thiết kế gốc cho một em bé sơ sinh.
> Ảnh `docs/playtest/mtt_vis_*.jpg` chỉ để tham khảo nội bộ, không đưa vào bản build, không phát hành.
> Bổ sung cho `PLAYTEST_MY_TALKING_TOM.md` (cơ chế đã có ở đó, không lặp lại).

**Cách đo:** quay màn hình (`screenrecord`, 540×1170) rồi tách khung ở 5–30 fps; số thời gian lấy theo số khung, sai số khoảng ±0,1–0,2 s. `screenrecord` không thu tiếng nên phần âm thanh chỉ ghi được những gì nhìn thấy. Trong phiên có lúc thiết bị nhận thao tác không phải của tôi (ví dụ bảng thông báo tự mở, chỉ số nhảy từ 5% lên 100%), nên các con số chỉ số dưới đây chỉ mang tính minh hoạ.

## A. Dựng hình / đồ hoạ

### A.1 Mô hình tô bóng (shading) nhân vật
- **Gradient mềm, không chia dải toon.** Bóng chuyển rất êm từ sáng sang tối (kiểu Lambert/half-Lambert có wrap), không thấy ranh giới cứng nào. Mặt tối không bị đen: tối nhất chỉ còn khoảng 45–55% độ sáng của mặt sáng, nghĩa là ánh sáng môi trường rất mạnh.
- **Phần lớn "ánh sáng" nằm sẵn trong texture.** Các vệt sáng trên trán, má, quanh mắt là hoa văn lông vẽ tay (vệt sáng/tối theo chiều lông) chứ không phải đèn thật, nên khi đầu xoay thì vệt sáng xoay theo. Độ khối đến từ AO vẽ sẵn (hốc tai, nếp cằm, dưới mũi, chỗ cổ nối áo đều tối hơn).
- **Không có viền đen (outline).** Đường bao là cạnh hình học thuần. Viền tối duy nhất là đường mí/lông mi vẽ quanh hốc mắt.
- **Không thấy rim light rõ.** Mép đầu, mép tai không có viền sáng; nhân vật tách khỏi nền nhờ **tương phản giá trị** (lông xám đậm trên nền tường xanh nhạt hoặc cam).
- **Độ bóng (specular)** chỉ có ở mũi (một vệt sáng mờ trên đầu mũi hồng) và mắt. Lông thì mờ hoàn toàn (matte).
- **Bề mặt lông:** không dùng shell/fins. Lông là texture diffuse vẽ nét sợi; riêng mép tai có dải "tua lông" vẽ trong texture. Thân áo là màu phẳng cộng AO.
- Ảnh: `playtest/mtt_vis_eyes.jpg`, `playtest/mtt_vis_living.jpg`.

### A.2 Mắt (`playtest/mtt_vis_eyes.jpg`)
- Lòng trắng có **bóng xám xanh mềm ở nửa trên** (bóng mí đổ xuống), sáng dần về mép dưới. Đây là chi tiết rẻ mà làm mắt "nằm trong hốc" chứ không dán lên mặt.
- Mống mắt to, chiếm **~65–70% chiều rộng mắt**: viền ngoài sẫm, giữa sáng hơn (gradient tâm), không có vân chi tiết.
- Con ngươi đen, **hình bầu dục đứng**, chiếm ~45% đường kính mống mắt.
- **Một chấm specular trắng** ở góc trên phải, **cùng phía ở cả hai mắt**, gần như cố định khi đầu xoay (giống highlight vẽ/billboard, không phải phản xạ thật). Không có chấm phụ thứ hai.
- Mí trên là **hình học thật** (mi đóng/mở và hạ nửa chừng khi mệt, xem ảnh bếp lúc buồn ngủ). Quanh hốc mắt có đường lông mi sẫm dày ~2–3 px ở 1080p.
- Chớp mắt: mi trên đi xuống nhanh, mắt nhắm hoàn toàn ≤0,2 s (thấy được 1 khung ở 5 fps).

### A.3 Bóng tiếp xúc / AO dưới nhân vật (`playtest/mtt_vis_shadow.jpg`)
- **Blob shadow hình bầu dục, rất mềm**, nằm ngay dưới hai bàn chân, rộng hơn vai một chút. Tối nhất khoảng 35–40% ở tâm và mờ dần ra mép; không thấy hình dạng bóng thật của tay chân. Đây rõ ràng là quad/decal giả, **không phải shadow map**.
- Sàn có các mảng sáng hình cửa sổ mờ do baked lighting; nhân vật **không nhận** những mảng đó.

### A.4 Phòng / nền
- **Ánh sáng nền nướng sẵn (baked)** hoàn toàn: phòng tắm có dải sáng chéo kiểu "god ray" vẽ trên tường, bếp có cửa sổ phát sáng, phòng ngủ có quầng sáng ấm quanh đèn ngủ. Chỉ đổi khi chuyển trạng thái sáng/tối.
- **Nền KHÔNG làm mờ, không có DOF.** Đồ vật nền sắc nét bằng nhân vật nhưng **ít chi tiết** (khối đơn giản, texture vẽ tay, màu phẳng). Nhân vật vẫn nổi lên nhờ nền **nhạt hơn và ít tương phản hơn** (tường xanh pastel có hoa văn chìm mờ).
- **Bảng màu:** độ bão hoà cao ở đồ vật (cam, xanh lá, đỏ, vàng gần thuần sắc), tường pastel bão hoà vừa, nhân vật xám trung tính. Mỗi phòng có một tông chủ đạo (khách: xanh ngọc + cam; bếp: xanh trời + cam đỏ; tắm: xanh ngọc lạnh; ngủ: xanh dương tối + nâu gỗ).
- **Chế độ tối (tắt đèn ngủ, `playtest/mtt_vis_bedroom.jpg` là lúc còn sáng):** cả cảnh chuyển sang **tông xanh tím đơn sắc, độ sáng ~25–30%**. Đèn ngủ vẫn giữ quầng cam ấm (sprite cộng sáng). Nhân vật cũng bị nhuộm xanh; chỉ còn mắt hơi sáng trước khi nhắm. Đổi trạng thái là **cắt tức thì trong 1 khung, không fade**, chỉ mi mắt và tư thế chuyển dần sau đó.

### A.5 Hậu kỳ, bloom, khử răng cưa
- Không thấy bloom thật. "Glow" chỉ có ở những sprite vẽ sẵn (quầng đèn, lấp lánh trên hộp quà).
- Không có tone-mapping kiểu "điện ảnh", vignette hay DOF. Màu ra thẳng kiểu sRGB.
- **Khử răng cưa yếu hoặc không có MSAA:** ở mép tai, mép mắt, mép mũi có bậc thang rõ khoảng 2 px ở độ phân giải gốc, giống như render ở độ phân giải thấp hơn màn hình rồi phóng lên (xem mép mắt trong `playtest/mtt_vis_eyes.jpg`). Ở khoảng cách nhìn bình thường thì không thấy vì texture mềm và tương phản mép thấp.

### A.6 Camera và khung hình (đo trên màn 1080×2340)
| Phòng | Tư thế | Nhân vật chiếm chiều cao màn | Vị trí ngang | Ghi chú |
|---|---|---|---|---|
| Phòng khách (`mtt_vis_living.jpg`) | đứng toàn thân | **~30%** (tai→chân); riêng đầu ~13% | giữa (x≈52%) | mắt nằm ở ~y 56% màn, thấp hơn giữa màn; đầu ≈ **45% chiều cao cơ thể** |
| Bếp (`mtt_vis_kitchen.jpg`) | ngồi sau bàn | đầu + vai ~22%; đầu ~17% | giữa | camera gần nhất, mặt rộng **~39% bề ngang màn** |
| Phòng tắm (`mtt_vis_bathroom.jpg`) | đứng trên thảm | **~30%** | **lệch phải (x≈63%)** | chừa chỗ bên trái cho bồn cầu/đạo cụ |
| Phòng ngủ (`mtt_vis_bedroom.jpg`) | nằm, chỉ lộ đầu | đầu ~16% | giữa | mặt rộng ~35% bề ngang màn |
- FOV dọc cảm giác **hẹp vừa (~35–45°)**: mặt sàn có phối cảnh nhẹ, đồ vật gần mép không bị kéo méo. Camera đặt **ngang ngực/cằm nhân vật, cúi xuống nhẹ (~5–10°)**, nên nhân vật nhìn thẳng vào người chơi.
- Khoảng 18% màn dưới là HUD, ~15% màn trên là thanh tiền/level, nên "sân khấu" thực chỉ còn ~65% chiều cao, nhân vật chiếm ~45% của phần đó.
- **Chuyển phòng = cắt cứng trong 1 khung**, không fade, không trượt camera. Nhân vật xuất hiện ngay trong tư thế của phòng mới. Màn bản đồ level thì mở bằng **tia sáng toả tròn trắng + phủ màu tím (~0,5 s)**.

## B. Cảm giác hoạt hoạ nhân vật

### B.1 Idle
- **Vòng thở/lắc lư:** đầu và thân nhấp nhô rất nhẹ, vòng khoảng 2–3 s, biên độ chỉ vài pixel; không thấy nhân vật đứng "đông cứng".
- **Chớp mắt:** đo 9 lần trong 18 s khi không có hành động, tức **trung bình 1 lần mỗi ~2 s (khoảng 1,4–3 s, ngẫu nhiên)**, mỗi lần nhắm ≤0,2 s. (Lúc đo nhân vật đang mệt nên có thể chớp nhiều hơn bình thường.)
- **Liếc mắt:** thỉnh thoảng mắt liếc sang bên khoảng 0,4 s rồi về giữa mà đầu không quay.
- **Hành động idle lớn** (ngáp + vươn vai, ngửa đầu, nhắm mắt): xuất hiện ở t≈2,8 s và t≈18,2 s, tức **khoảng cách ~15 s, mỗi lần ~2 s**. Còn có vẫy tay và nhìn quanh (đã ghi ở PLAYTEST).
- **Tâm trạng đổi idle:** lúc mệt thì mí hạ nửa, lông mày xếch buồn, đầu cúi; lúc vui (100%) thì cười mỉm thường trực, mắt mở to. Cùng một vòng idle, chỉ khác "lớp mặt" (biểu cảm cộng thêm).
- **Đuôi** đung đưa chậm phía sau. Tai gần như đứng yên trong idle; tai chỉ bị kéo theo đầu khi có phản ứng mạnh.

### B.2 Phản ứng chạm: độ trễ, thời lượng, squash & stretch
- **Độ trễ:** tư thế phản ứng đã có ngay ở khung đầu tiên sau chạm (ước ~1–3 khung, dưới 100 ms; không đo được chính xác vì video ghi khung thay đổi theo biến). **Không có anticipation** trước phản ứng do chạm: đòn đến là bật ngay vào tư thế cực đại, mọi cảm giác mềm nằm ở **pha hồi**.
- **Chạm mũi/mặt** (`playtest/mtt_vis_squash.jpg`, 9 khung cách nhau 0,1 s):
  1. 0–0,1 s: đầu bật ngửa ra sau (cằm hếch, mũi lõm), tư thế cực đại ngay lập tức.
  2. 0,1–0,2 s: đầu bật về phía trước.
  3. 0,2–0,7 s: **đầu bị nén theo chiều dọc ~15–20% và phình ngang ~10%**, má phồng, mắt nhắm tịt, miệng mím, kèm lắc nhẹ trái/phải.
  4. 0,7–0,8 s: bật về bình thường rồi cười. **Tổng ~0,8 s.**
- **Chạm đầu:** ngửa lên nhìn rất ngắn (0,1 s), rồi đầu bị ép xuống/lún vào vai và nén dọc, nhắm mắt. **Tổng ~1,0–1,2 s.**
- **Chạm bụng / ngực:** gập người, hai tay ôm bụng, đầu cúi. **~1,2 s.**
- **Vuốt ngang qua mặt** (vuốt 250 ms): đầu nghiêng sang bên, nhắm mắt cười, **~1,2 s**. Vuốt nhanh mạnh hơn thì ra kiểu "bị gạt lệch" như PLAYTEST đã ghi, tức tốc độ vuốt chọn phản ứng.
- **Vuốt ve chậm (lên/xuống, 1,5 s mỗi lượt):** không phải phản ứng một lần mà là **trạng thái kéo dài**: mắt nhắm khoan khoái, đầu ngửa/nghiêng theo tay suốt thời gian vuốt; thả tay khoảng 0,5–1 s sau thì mắt mới mở lại.
- **Từ chối ăn (Ăn 99%):** lắc đầu, mím miệng, ~1 s; số món không giảm.
- **Ngủ:** sau khi tắt đèn, mí hạ dần trong ~2,5 s, ngáp ~1 s, rồi quay đầu sang bên nhắm mắt; "Zzz" là sprite bay lên, to dần rồi mờ đi, khoảng 1 chữ mỗi ~0,7 s.

### B.3 Chen ngang và hoà trộn
- **Phản ứng không bị ngắt:** chạm 10 lần trong ~3 s vào ngực chỉ ra **đúng 1 phản ứng (~1,2 s)**, các lần chạm trong lúc đang phản ứng bị bỏ qua, sau đó nhân vật về idle. Muốn "hạ đo ván" phải dồn dập hơn (~8 lần/2 s theo PLAYTEST), tức có bộ đếm combo riêng chứ không xếp hàng phản ứng.
- Chuyển idle ↔ phản ứng: tư thế nhảy thẳng vào phản ứng (không blend vào), nhưng **pha về idle có blend ~0,1–0,2 s**, không thấy giật.
- **Không bám theo ngón tay:** kéo ngón tay chậm 3 s ngang qua phía trên đầu, mắt và đầu không đuổi theo. Gaze chỉ do animation điều khiển.

### B.4 Âm thanh so với hình
- Không thu được tiếng (screenrecord không có audio). Nhìn hình thì miệng mở/khép theo nhịp "nói" ở vài khung idle và lúc hồi phản ứng, nên nhiều khả năng tiếng được phát trùng khung cực đại của phản ứng.

## C. Cảm giác theo vùng cơ thể và tính năng lặp giọng

| Vùng / thao tác | Phản ứng | Thời lượng | Squash/biến dạng |
|---|---|---|---|
| Mũi/mặt, chạm | bật ngửa, rồi nén mặt, nhắm tịt | ~0,8 s | mạnh: dọc −15–20%, ngang +10% |
| Đỉnh đầu, chạm | ngửa nhanh rồi lún xuống | ~1,0–1,2 s | nén dọc vừa |
| Bụng/ngực, chạm | gập người ôm bụng | ~1,2 s | thân gập, không thấy bụng phình rõ |
| Chân, chạm | nhảy, giơ nắm tay (PLAYTEST) | ~1 s | ít |
| Vuốt qua mặt | nghiêng đầu (chậm) / bị gạt lệch (nhanh) | ~1,2 s | má lệch |
| Vuốt ve chậm | nhắm mắt khoan khoái, kéo dài theo tay | khi còn vuốt +0,5–1 s | không |
| Giữ yên một chỗ (2,5 s trên bụng) | phản ứng như chạm bụng, không có hành động "giữ" riêng | ~1,2 s | |
| Chạm dồn dập | 1 phản ứng, phần thừa bị bỏ; đạt ngưỡng thì ngã | | |

**Lặp giọng (micro):** game **liên tục cố mở micro** ở phòng khách. Trên máy này micro đang bị khoá ở cấp hệ điều hành (công tắc quyền riêng tư), nên mỗi lần game nghe thì Android hiện toast "Access Blocked – My Talking Tom" (thấy lặp lại mỗi vài giây). Không có hộp thoại xin quyền nào hiện ra và tôi không thay đổi quyền, nên **chưa xác nhận được** cách game báo hiệu đang nghe (tai, miệng) hay cách khớp môi khi lặp giọng. Ý nghĩa thiết kế: tính năng lặp giọng cần quyền mic thường trực; Baby Love không nên phụ thuộc vào nó.

## D. Lớp phản hồi
- **Hạt (particle):** bọt tắm là **cụm sprite cầu trắng chồng lên nhau, có bóng xám xanh nhẹ, đục** (`playtest/mtt_vis_foam.jpg`), dính vào vị trí chà và nở dần theo số lần chà. "Zzz" là sprite chữ. Hộp quà UI có sao lấp lánh "+". **Không thấy tim/sao bay ra** khi vuốt ve hay chạm.
- **Rung màn hình:** không thấy ở các phản ứng chạm. Cú "mạnh" được thể hiện hoàn toàn bằng biến dạng của nhân vật.
- **UI pop:** hộp quà ở góc phòng nảy lên định kỳ để gây chú ý (~1 lần/3–4 s); nhãn % bật lên trên nút phòng; badge đỏ có số. Mở bản đồ level có burst tia sáng.
- **Haptic:** không quan sát được qua adb.
- **Âm thanh:** không thu được (xem B.4).

## Áp dụng cho Baby Love (thiết kế gốc, three.js / WebGL 2, ≤60 draw call, ≤80k tam giác, bản đầu không có bóng realtime và hậu kỳ)

### Dựng hình em bé
1. **Shader da = ramp mềm + wrap lighting:** `MeshLambertMaterial` tuỳ biến bằng `onBeforeCompile`, hoặc ShaderMaterial riêng, với `NdotL` wrap 0,5 tra vào **ramp texture 1D (256×1)** đi từ hồng đào ấm sang hồng cam bão hoà ở vùng bóng, tránh xám. Mặt tối không thấp hơn ~55% độ sáng. Không chia dải toon cứng.
2. **AO nướng vào texture/vertex color:** khoé mắt, dưới cằm, nếp cổ tay, nếp đùi, khe ngón, quanh rốn. Đây là nguồn "độ khối" chính, không tốn gì lúc chạy.
3. **Rim/fresnel trong shader** (`pow(1−N·V, 3) × 0,25`, màu kem ấm) thay cho đèn ngược, giúp bé tách khỏi nền pastel, nhất là ở phòng ngủ tối. Đây là điểm Baby Love có thể đẹp hơn tham chiếu, vì tham chiếu không có rim.
4. **Subsurface giả:** cộng một chút đỏ vào vùng bóng theo `(1−NdotL)` và ở tai, mũi, má (mask đỏ trong kênh texture). Má hồng là decal riêng, có thể tăng độ đậm khi bé vui hay khóc.
5. **Mắt riêng biệt, 3 lớp:** lòng trắng có gradient bóng mí ở nửa trên (vẽ sẵn); mống mắt to ~65% (bé sơ sinh mắt tối màu, nâu/xám xanh); con ngươi tròn (không bầu dục); **1 chấm highlight lớn + 1 chấm nhỏ** trên quad billboard cố định theo hướng đèn chính, đặt cùng phía ở hai mắt. Mi trên là hình học thật hoặc blendshape để chớp và lim dim.
6. **Không outline** (tiết kiệm draw call), hoặc chỉ dùng đường mi vẽ trong texture.
7. **Blob shadow:** 1 quad, texture radial 64×64, tâm tối ~35%, scale theo khoảng cách hông–sàn (bé nảy lên thì bóng nhỏ và nhạt đi). Ở phòng ngủ dùng blob trên đệm hoặc nôi. Chỉ tốn 1 draw call.
8. **Phòng:** lightmap nướng trong Blender (1 lightmap mỗi phòng, 1024² là đủ), đồ vật ít chi tiết, gộp mesh theo atlas để cả phòng ≤25–30 draw call. Tường pastel tương phản thấp, đồ vật bão hoà cao, bé ở giữa có tương phản giá trị cao nhất. Không cần DOF.
9. **Ngủ/tối:** đổi uniform "night tint" (nhân màu xanh tím, độ sáng ~30%) cho mọi material cùng lúc, đèn ngủ là sprite cộng sáng. Có thể fade 0,3 s, rẻ hơn và dịu hơn tham chiếu (cắt cứng).
10. **Khử răng cưa:** dùng `antialias: true` (MSAA 4× trên WebGL 2 khi được), `pixelRatio = min(devicePixelRatio, 2)`; máy yếu hạ 1,5. Tham chiếu răng cưa rõ, nên đây là chỗ dễ vượt.
11. **Khung hình:** bé ~28–32% chiều cao màn khi ở toàn thân (phòng chơi, phòng tắm); mặt rộng ~35–40% bề ngang khi cận (ăn, ngủ). Mắt bé đặt ở ~55% chiều cao màn. FOV dọc ~35–40°, camera ngang ngực, cúi 5–10°. Đầu bé ≈ 40–45% chiều cao cơ thể (tỷ lệ sơ sinh vốn đã đúng như vậy).

### Hoạt hoạ và cảm giác
12. **Idle nhiều lớp (additive):** thở (bụng và ngực phồng, vòng 2,5–3 s vì bé thở nhanh hơn người lớn), chớp mắt ngẫu nhiên 2–5 s một lần (trẻ sơ sinh chớp ít hơn người lớn, nên **thưa hơn** tham chiếu, mỗi lần 0,15 s), liếc mắt 4–8 s một lần, cử động tay chân "đạp" ngẫu nhiên. **Hành động idle lớn mỗi 12–20 s** (ngáp, mút tay, vươn vai, nấc cụt, cười trong mơ), mỗi cái 1,5–2,5 s.
13. **Phản ứng chạm: không trễ, không anticipation, hồi mềm.** Bắt đầu phản ứng ngay trong cùng frame nhận pointerdown (≤1 frame). Pha "đến" 0,05–0,1 s, pha squash 0,3–0,5 s, pha hồi có overshoot nhỏ (spring với damping ~0,5), tổng 0,8–1,2 s.
14. **Squash & stretch cho bé:** làm bằng xương phụ (scale bone ở má, bụng, đầu) hoặc blendshape, mức **dọc −10–15%, ngang +8–10%**, nhẹ hơn tham chiếu một chút cho hợp em bé. Chạm má → má phồng rồi rung lò xo 0,4 s. Chạm bụng → bụng lún rồi bật về, bé cười khúc khích. Chạm bàn chân → co chân, ngón xoè.
15. **Khoá phản ứng + đếm combo:** khi đang phản ứng thì không xếp hàng phản ứng mới, nhưng vẫn đếm số lần chạm. Vượt ngưỡng (ví dụ 6 lần/2 s) thì chuyển sang mếu rồi khóc (thay cho "ngã"), và có thời gian dỗ.
16. **Vuốt ve là trạng thái liên tục:** khi ngón tay còn di chuyển trên đầu hoặc bụng thì bé nhắm mắt, mặt dãn, đầu nghiêng theo hướng tay. Thả tay 0,5 s sau mới mở mắt. Tốc độ vuốt quyết định phản ứng: chậm (<600 px/s) là vuốt ve, nhanh là giật mình.
17. **Mắt bám theo ngón tay (điểm vượt tham chiếu):** khi ngón tay giữ trên màn, look-at cho xương mắt (tối đa ±15°) và đầu (±10°, trễ 0,2 s) đuổi theo ngón tay. Rẻ, và rất "em bé" (trẻ nhìn theo vật).
18. **Âm thanh trùng khung cực đại** của phản ứng (pha "đến"), không chờ hết animation. Tiếng bé (gù gù, khúc khích, mếu) tự thu hoặc tổng hợp, hoàn toàn gốc.
19. **Không làm lặp giọng qua mic ở bản đầu:** cần quyền mic thường trực, nhạy cảm riêng tư với trẻ em. Thay bằng "bé bập bẹ đáp lại" khi người chơi chạm nút "nói chuyện".

### Lớp phản hồi
20. **Hạt rẻ:** 1 InstancedMesh hoặc `Points` dùng chung cho tim nhỏ khi vuốt ve (1 hạt mỗi ~0,4 s, bay lên 0,8 s rồi mờ), bong bóng xà phòng và bọt tắm (cụm sprite cầu trắng đục có bóng xanh nhạt như cách tham chiếu làm), sao khi lên level. Tất cả chung 1 atlas, 1 draw call. Tham chiếu không có tim khi vuốt ve; Baby Love thêm vào để phản hồi rõ hơn với trẻ nhỏ.
21. **Không rung màn hình** với tương tác em bé; dùng biến dạng nhân vật và UI pop (scale 1→1,15→1 trong 0,25 s) cho nút và chỉ số. Haptic `navigator.vibrate(10–20)` nhẹ khi chạm, nếu thiết bị hỗ trợ.
22. **Chuyển phòng:** tham chiếu cắt cứng. Baby Love có thể cắt cứng kèm một lớp fade trắng 0,15 s để giảm giật mà không tốn chi phí.

### Ước lượng ngân sách cho cảnh (mục tiêu)
| Thành phần | Draw call | Tam giác |
|---|---|---|
| Bé (thân skinned 1 material + mắt 2 + mi/miệng 1 + tóc/khăn 1) | 5–6 | 15–25k |
| Blob shadow | 1 | 2 |
| Phòng (lightmap, gộp atlas) | 20–30 | 30–45k |
| Hạt (instanced) | 1–2 | <2k |
| UI 3D/sprite | 5–10 | nhỏ |
| **Tổng** | **≤50** | **≤75k** |

## Ảnh tham khảo (nội bộ)
- `playtest/mtt_vis_living.jpg`: phòng khách, khung hình toàn thân, nền baked.
- `playtest/mtt_vis_kitchen.jpg`: bếp, khung cận nửa thân.
- `playtest/mtt_vis_bathroom.jpg`: phòng tắm, nhân vật lệch phải, dải sáng nướng trên tường.
- `playtest/mtt_vis_bedroom.jpg`: phòng ngủ lúc sáng đèn, quầng sáng sprite của đèn.
- `playtest/mtt_vis_eyes.jpg`: cấu tạo mắt (bóng mí trên lòng trắng, highlight 1 chấm, răng cưa ở mép).
- `playtest/mtt_vis_squash.jpg`: chuỗi 9 khung (0,1 s/khung) phản ứng chạm mũi, squash rồi hồi.
- `playtest/mtt_vis_foam.jpg`: bọt tắm dạng cụm sprite.
- `playtest/mtt_vis_shadow.jpg`: blob shadow mềm dưới chân.
