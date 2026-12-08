# Baby Love · QA chuyển động trên điện thoại

**Bản thử** `feat/four-screens` tại `0b45ce9`, Chrome headless, SwiftShader, 390 × 844 CSS px, DPR 2. Bốn phòng, sáu trạng thái, 18 clip khác nhau và 22 lượt chấm theo góc máy. F01–F10 là mười pha từ đầu đến 90% chu kỳ, đọc theo hàng ngang. Thời gian trên ảnh là `clipTime` thực tế của mixer.

Mỗi trạng thái đã chạy tự nhiên ít nhất 62 giây sau `playIdle(null)`. Lượt bổ sung dùng cùng renderer và camera, điều khiển timestamp của callback khung hình qua CDP để chụp mười pha cách đều sau `playIdle(clip)`, và 15 khung cách 33,3 ms quanh một lần pool tự đổi. Các sheet clip crop canvas ở 2 pixel ảnh/CSS px. Sheet tương tác giữ cả giao diện. Điểm 1 là lỗi phá tư thế, 2 là chuyển động khó đọc, 3 là dùng được nhưng thấy nhược điểm, 4 là tự nhiên với lỗi nhỏ, 5 là đạt cả chuyển động và tiếp xúc.

## Điểm từng clip

### Nhà

Cả hai chân nhìn được trên thảm. Dáng chân đứng vững suốt vòng khá già dặn đối với nhân vật sơ sinh. Không thấy khuỷu đảo chiều hoặc chân xuyên mặt thảm ở góc chính diện.

| Clip và sheet | Điểm /5 | Nhận xét tại góc chơi | Mức độ | Đề xuất |
|---|---:|---|---|---|
| [stand_idle](home-stand_idle.jpg) | 2 | F01–F10. Người lắc nhẹ, hai tay buông và bàn chân giữ chỗ. Nụ cười, mắt hướng trước và ngón tay giữ dáng gần suốt vòng. | nên sửa | ART · Thêm một lần đổi chân trụ, để vai và bàn tay theo sau. |
| [stand_idle_b](home-stand_idle_b.jpg) | 4 | F03–F08. Hai tay mở lệch nhịp, hông chuyển nhẹ mà chân vẫn bám. Ánh nhìn ít đi cùng bàn tay. | nit | ART · Cho mắt liếc sang tay mở trước. |
| [stand_idle_c](home-stand_idle_c.jpg) | 4 | F03–F08. Một tay lên ngang ngực, tay kia buông. Khoảng giữ dài khiến cử chỉ có đoạn chững. Chưa thấy tay xuyên ngực. | nit | ART · Thả cổ tay hoặc nới ngón sớm hơn khi tay còn ở ngực. |
| [stand_idle_d](home-stand_idle_d.jpg) | 3 | F04–F08. Hai bàn tay đưa lên rất rõ, hai khuỷu cùng lên rồi giữ ngang nhau. Biên độ đủ lớn nhưng nhịp giống tập động tác. | nên sửa | ART · Lệch thời điểm đạt đỉnh và hạ tay giữa hai bên. |

### Bếp

Khay che từ bụng dưới xuống. Có thể kiểm tra tay so với mặt khay; mông, chân và điểm tựa ghế khuất hoàn toàn.

| Clip và sheet | Điểm /5 | Nhận xét tại góc chơi | Mức độ | Đề xuất |
|---|---:|---|---|---|
| [highchair_idle](kitchen-highchair_idle.jpg) | 2 | F01–F10. Hai nắm tay lơ lửng trên mép khay, ít đổi dáng. Bát và khay cho mốc nhìn rất rõ nhưng hai tay gần như không tiến gần chúng. | nên sửa | ART · Cho một cẳng tay tựa khay rồi nhấc lên, thêm mở ngón. |
| [highchair_idle_b](kitchen-highchair_idle_b.jpg) | 3 | F02–F08. Hai cổ tay có xoay, bàn tay nhìn chính diện vẫn thành hai nắm nhỏ. Khó phân biệt đoạn chuẩn bị và kết thúc. | nên sửa | ART · Xoay một bàn tay ra khỏi trục máy, cho thấy phần ngón mở. |
| [highchair_idle_c](kitchen-highchair_idle_c.jpg) | 4 | F03–F07. Tay bên trái ảnh vươn về phía bát, khuỷu tách khỏi thân. Có hướng đích rõ, nhưng khi thu tay ánh mắt vẫn gần hướng trước. | nit | ART · Dẫn mắt về phía bát ngay trước nhịp với. |
| [highchair_idle_d](kitchen-highchair_idle_d.jpg) | 3 | F04–F08. Bé cúi đầu, nhìn được qua vị trí lọn tóc và cằm. Hai tay hạ ít, hình bàn tay gần trùng với tư thế chờ. | nit | ART · Cho một tay bám mép khay khi đầu cúi. |

### Phòng tắm · bồn

Nước bán trong suốt cho thấy đùi nhưng thành bồn che đáy. Hình chiếu tay chồng lên đường nước chưa đủ để kết luận tay xuyên mesh.

| Clip và sheet | Điểm /5 | Nhận xét tại góc chơi | Mức độ | Đề xuất |
|---|---:|---|---|---|
| [tub_idle](tub-tub_idle.jpg) | 3 | F01–F10. Tay quạt hai bên, cổ tay xoay nhìn được trên nền bồn trắng. Đường nước phẳng, không cho thấy lúc tay chạm hoặc rời nước. | nên sửa | ART + DEV · Đồng bộ độ thấp của tay với gợn nhỏ đúng vị trí chạm. |
| [tub_idle_b](tub-tub_idle_b.jpg) | 3 | F02–F08. Tay trái và phải lên xuống khác nhau nhưng đường nước và thân dưới ít thay đổi. Khó đọc được lực đập nước. | nên sửa | ART · Tách rõ pha nâng, hạ và dừng ở mặt nước. |
| [tub_idle_c](tub-tub_idle_c.jpg) | 4 | F03–F08. Bàn tay khép và đưa lên luân phiên; dáng tay đọc rõ hơn clip gốc. Mặt vẫn hướng ra máy khi bé chơi với nước. | nit | ART · Cho cằm và mắt đi theo tay đang nâng. |

### Phòng tắm · bàn thay

Góc từ trên giúp thấy cả ngón lẫn chân. Bóng đệm mềm và lưng bị thân che; không thể đo khe hở dưới lưng từ góc người chơi.

| Clip và sheet | Điểm /5 | Nhận xét tại góc chơi | Mức độ | Đề xuất |
|---|---:|---|---|---|
| [lie_idle](changing-lie_idle.jpg) | 2 | F01–F10. Hai tay cạnh tai, hai gối co và mắt mở. Nền đệm phẳng giúp nhìn rõ toàn thân nhưng dáng gần như đứng hình. | nên sửa | ART · Thêm một nhịp đạp lệch bên và chuyển động bụng khi hít vào. |
| [lie_idle_b](changing-lie_idle_b.jpg) | 4 | F02–F09. Hai tay mở khép quanh thái dương, trái phải lệch pha. Bàn chân gần giữ vị trí, các đầu ngón đôi lúc nhập với viền tai. | nit | ART · Chừa khoảng nền giữa ngón và vành tai ở đỉnh động tác. |
| [lie_idle_c](changing-lie_idle_c.jpg) | 3 | F03–F08. Tay và chân cùng hạ rồi giữ gần song song. Cử chỉ có biên độ tốt nhưng cả bốn chi đổi pha gần cùng lúc. | nên sửa | ART · Cho một gối bật lại sớm hơn và một tay theo sau. |
| [lie_idle_d](changing-lie_idle_d.jpg) | 3 | F04–F08. Tay bên phải ảnh cuộn về má, bên kia vẫn cạnh tai; chuyển động cổ tay nhỏ và dễ mất trong mảng da cùng màu. | nit | ART · Xoay lòng bàn tay ra nền đệm, giữ nguyên điểm tựa vai. |

### Phòng ngủ · bật đèn

Giường có họa tiết dày và bé nhỏ hơn ở bàn thay. Mắt mở đúng trạng thái; vị trí lưng tiếp xúc đệm khuất.

| Clip và sheet | Điểm /5 | Nhận xét tại góc chơi | Mức độ | Đề xuất |
|---|---:|---|---|---|
| [lie_idle](light-lie_idle.jpg) | 2 | F01–F10. Mắt mở hợp trạng thái thức. Dáng hai tay cạnh đầu gần như cố định; hoa văn đệm còn dễ thấy hơn nhịp thở. | nên sửa | ART · Tăng nhẹ nhịp bụng, thả một khuỷu, thêm liếc mắt. |
| [lie_idle_b](light-lie_idle_b.jpg) | 4 | F02–F09. Tay trái rồi tay phải mở khỏi má. Viền tay rõ khi ra ngoài đầu nhưng trở nên khó thấy khi ngón quay về sát tai. | nit | ART · Chỉnh đường về của ngón để giữ khe hở với tai. |
| [lie_idle_c](light-lie_idle_c.jpg) | 3 | F03–F08. Hai tay từ má hạ về sườn, hai chân cùng duỗi; nhìn rõ từ trên xuống nhưng động tác quá đồng bộ cho một bé nằm chơi. | nên sửa | ART · Tách nhịp chân khỏi tay và so le hai gối. |
| [lie_idle_d](light-lie_idle_d.jpg) | 3 | F04–F08. Một tay đưa về mặt và chân đổi góc nhẹ. Ở khoảng cách của máy ngủ, chuyển động ngón bị chìm cạnh má. | nit | ART · Dịch đường bàn tay ra ngoài đường viền má vài pixel. |

### Phòng ngủ · tắt đèn

Hai mắt nhắm cả ba clip. Ánh sáng tím làm ngón và cổ tay ít tương phản. Mặt đệm dưới lưng bị che.

| Clip và sheet | Điểm /5 | Nhận xét tại góc chơi | Mức độ | Đề xuất |
|---|---:|---|---|---|
| [sleep_idle](dark-sleep_idle.jpg) | 3 | F01–F10. Hai mắt nhắm suốt vòng, nét mặt thư giãn; tay sát sườn và ngực gần như đứng yên. Chữ Z dễ thấy hơn nhịp thở. | nên sửa | ART · Tăng chuyển động ngực vừa đủ thấy trên màn điện thoại, giữ yên đầu. |
| [sleep_idle_b](dark-sleep_idle_b.jpg) | 4 | F04–F08. Một bàn tay cuộn dần lên áo rồi thả, tay kia yên. Cử chỉ đủ nhỏ cho giấc ngủ, đầu ngón hơi lẫn vào thân. | nit | ART · Cho đầu ngón bắt sáng hoặc nghiêng cổ tay nhẹ ở đỉnh. |
| [sleep_idle_c](dark-sleep_idle_c.jpg) | 3 | F03–F08. Một tay giơ cao cạnh đầu, giữ nhiều khung trong khi mắt vẫn nhắm và thân ít đổi. Cảm giác giống đang vẫy khi thức. | nên sửa | ART · Hạ đỉnh khuỷu và cho tay rơi mềm, rút ngắn đoạn giữ. |

## Pool tự nhiên và crossfade

Các mốc dưới đây tính bằng giây kể từ lúc nhả khóa. G là clip gốc ở bảng tương ứng, B/C/D là hậu tố. Log chỉ ghi khi tên đổi, nên một đoạn G dài có thể chứa hai vòng. FPS là số callback quan sát được trong thời gian thực, gồm chi phí đọc lại ảnh qua SwiftShader. P95 là khoảng thời gian giữa hai callback ở phân vị 95.

**Nhà** · 62.1 s · 10 lần đổi · 6.0 FPS · P95 418 ms. 0.1 D → 0.4 G → 5.3 D → 11.4 G → 19.4 B → 25.5 G → 33.5 D → 39.7 B → 46.6 G → 54.7 B → 60.7 G. [Ảnh chạy thật](home-transition.jpg) · [Chuyển cảnh 30 Hz](home-blend-30hz.jpg)

**Bếp** · 62.1 s · 8 lần đổi · 1.6 FPS · P95 1719 ms. 0.4 D → 7.7 G → 11.9 B → 18.6 C → 24.7 D → 32.2 G → 38.2 D → 45.7 C → 51.9 G. [Ảnh chạy thật](kitchen-transition.jpg) · [Chuyển cảnh 30 Hz](kitchen-blend-30hz.jpg)

**Phòng tắm · bồn** · 62.3 s · 11 lần đổi · 2.8 FPS · P95 997 ms. 0.0 C → 5.0 G → 8.5 C → 14.6 G → 17.6 B → 23.4 G → 26.8 B → 32.2 C → 38.5 G → 45.2 C → 51.6 G → 57.7 C. [Ảnh chạy thật](tub-transition.jpg) · [Chuyển cảnh 30 Hz](tub-blend-30hz.jpg)

**Phòng tắm · bàn thay** · 62.4 s · 9 lần đổi · 2.3 FPS · P95 1280 ms. 1.3 D → 6.8 C → 14.8 G → 19.9 B → 26.4 G → 31.1 D → 37.1 G → 41.4 C → 49.9 G → 58.3 C. [Ảnh chạy thật](changing-transition.jpg) · [Chuyển cảnh 30 Hz](changing-blend-30hz.jpg)

**Phòng ngủ · bật đèn** · 62.1 s · 12 lần đổi · 8.8 FPS · P95 242 ms. 0.0 D → 0.5 G → 4.9 D → 10.9 G → 15.4 B → 21.4 G → 29.5 D → 35.5 G → 39.8 C → 47.1 G → 51.1 B → 57.2 G → 61.5 B. [Ảnh chạy thật](light-transition.jpg) · [Chuyển cảnh 30 Hz](light-blend-30hz.jpg)

**Phòng ngủ · tắt đèn** · 62.1 s · 9 lần đổi · 9.1 FPS · P95 234 ms. 0.0 C → 0.4 G → 8.4 C → 16.5 G → 20.9 C → 29.3 G → 37.5 C → 45.8 B → 53.9 G → 58.2 B. [Ảnh chạy thật](dark-transition.jpg) · [Chuyển cảnh 30 Hz](dark-blend-30hz.jpg)

Trong sáu đoạn chụp dày, đầu, hông, cổ tay, khuỷu, ngón trỏ và mũi chân không bật sang một vị trí xa ở ranh giới đổi tên. Độ dịch chuyển 2D lớn nhất của các mốc giữa hai khung 33,3 ms lần lượt là 0,21 px ở nhà, 0,17 px ở bếp, 1,70 px ở bồn, 0,92 px ở bàn thay, 0,57 px khi bật đèn và 0,55 px khi tắt đèn. Không thấy gãy khuỷu, xoắn ngón hoặc đổi nhầm họ clip trong các đoạn này. Chữ Z vẫn trôi độc lập khi pool ngủ đổi clip.

Ở tốc độ thật, bếp nhiều lần bỏ qua toàn bộ 300 ms chuyển tiếp. Lượt đối chứng sáu giây không đọc ảnh cho 2,5 FPS ở bếp và 11,7 FPS ở nhà. Số đo áp dụng cho máy chạy SwiftShader này. Cần đo trên GPU điện thoại trước khi kết luận mức ảnh hưởng trên thiết bị.

## Tương tác và chuyển phòng

Các thao tác dùng sự kiện chạm qua CDP vào tọa độ màn hình. Đồ được cấp bằng `grant` trước khi kéo từ khay. Ảnh hàng đầu là bốn phản ứng ở nhà, hàng hai là bốn lần kéo đồ và hàng ba có hai cấp tài khoản thử cùng trạng thái đèn. [Sheet thao tác](tuong-tac.jpg)

| Phép thử | Kết quả nhìn thấy và log |
|---|---|
| Chạm đầu, bụng | Đầu → `laugh` và sao; bụng → `giggle` và tim. Phản hồi dễ phân biệt bằng hiệu ứng, nét mặt khá giống nhau. |
| Vuốt qua đầu | `stroke-move` trên `hit_head` có `petting=true`; lúc nhấc ngón ghi `stroke-end`, `petting=false`. Clip đứng vẫn chạy bên dưới. |
| Đưa ngón vào tay trái của bé | `hit_hand_L` kích hoạt `grasp` bằng clip, chỉ tay bên phải ảnh đưa lên. Ngón tay người chơi có hình trụ dài, nhìn như một que khi đứng cạnh má. **Nên sửa · ART** chỉnh đầu và độ thuôn của ngón. |
| Nhà, lục lạc | `wave_arms` chen vào idle, hai tay dang ra, tâm trạng +10. Icon lục lạc bay lên gần trán, tách xa hai tay. |
| Bếp, bình sữa | `eat`, bình giảm 7 → 6, độ no +22. Bình và nhãn điểm bay lên vùng trán; khó đọc là bé đang uống. |
| Bồn, sữa tắm | `bath`, số lượng 6 → 5, vệ sinh +21. Idle chuyển sang B khi phản ứng chạy; bé vẫn trong bồn. |
| Bàn thay, bỉm | `kick`, số lượng 7 → 6; nhãn “Đã dùng” trên bụng. Bé giữ tư thế nằm. |
| Ngủ, núm ti | Hồ sơ thử cấp 2, xóa hồi chiêu riêng cho từng lượt. Bật đèn → `soothe`; tắt đèn → `sleep_stir` và mắt nhắm. Cả hai lượt tâm trạng +8. Kéo lại khi đang hồi hiện đúng thông báo. Icon núm ti phủ trán ở cả hai trạng thái. |

**Khóa cấp bị bỏ qua khi kéo.** Tái hiện ở hồ sơ thử cấp 1, cấp sở hữu núm ti rồi kéo từ ô “Mở ở level 2” lên bé. Trước thao tác, nút có `disabled=true`. Sau thao tác, log là `soothe`, tâm trạng +8 và save ghi thời gian hồi. Mức **nên sửa · DEV**. Kiểm tra điều kiện cấp tại lúc áp dụng vật phẩm và tại handler thả. Xem `src/ui/ItemTray.ts:134`, `src/core/care.ts:6`. Điều kiện tái hiện là đã sở hữu món dù chưa đủ cấp.

**Đèn và điều hướng.** Sáu lần chạm liên tiếp lên nút đèn cho đúng chuỗi thức/ngủ, `lie_idle`/ `sleep_idle` và đúng nút hành động cuối. Khi chạm liên tiếp Nhà → Bếp → Tắm → Ngủ → Tắm → Bếp → Nhà → Ngủ, trình duyệt ghi đủ tám click. Sau lần cuối 0,95 s vẫn thấy Nhà; 3,5 s sau lần kiểm đó đã ổn định ở Ngủ. Lượt đối chứng gọi click trên các nút cách nhau 35 ms cũng kết thúc đúng Ngủ, camera và tab đang chọn khớp. Độ trễ nhận thấy trên SwiftShader; chưa thấy kẹt màn. Không ghi nhận console error của trang hay ngoại lệ JavaScript trong các lượt có giám sát.

## Top 5 vấn đề ưu tiên

1. **DEV · Nên sửa — núm ti khóa cấp vẫn dùng được.** Ưu tiên kiểm điều kiện dùng vật phẩm tại `useItem`. Tiêu chí đạt là hồ sơ cấp 1 không đổi điểm và không bắt đầu hồi chiêu khi thả món bị khóa.
2. **DEV · Nên sửa — bếp giật mạnh nhất.** Lượt không chụp ảnh chỉ đạt 2,5 FPS trên SwiftShader, làm mất cả đoạn blend. Đo chi phí render của bếp trên thiết bị mục tiêu trước khi chỉnh animation.
3. **ART · Nên sửa — clip gốc nằm và ngồi gần như bất động.** Trong mười pha của `lie_idle` ở bàn thay, cổ tay chỉ dịch khoảng 0,5 CSS px. Thêm nhịp bụng hoặc một lần chuyển trọng lượng đủ thấy ở góc chơi.
4. **DEV + ART · Nên sửa — đồ bay sai vị trí giải phẫu.** Bình sữa và núm ti xuất hiện ở trán; lục lạc cũng không đến tay. Dùng mốc miệng hoặc bàn tay tương ứng rồi kiểm lại qua camera người chơi. Xem `src/main.ts:329`.
5. **ART · Nên sửa — nhịp chi quá đồng bộ.** Rõ nhất ở hai tay của `stand_idle_d` và cả tay lẫn chân của `lie_idle_c`. Dịch thời điểm đạt đỉnh và thả lỏng từng bên để giữ được biên độ hiện tại mà cử chỉ bớt máy móc.
