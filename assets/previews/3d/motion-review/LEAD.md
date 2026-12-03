# Baby Love · QA chuyển động — LEAD (Claude)

Bản `feat/four-screens` @ 0b45ce9, Chrome headless SwiftShader 390×844. Mỗi clip ép bằng `playIdle`, 8 khung cách ~0,85 s, crop vùng bé; sau đó thả pool tự chọn 40 s mỗi màn. Ảnh: scratchpad `motion/C_<màn>__<clip>.jpg`. Báo cáo Codex astra cùng thư mục: [REPORT.md](codex/REPORT.md).

## Điểm (1–5) — LEAD / Codex

| Màn | Clip | LEAD | Codex | Nhận xét LEAD |
|---|---|---:|---:|---|
| Nhà | stand_idle | 2 | 2 | Chỉ lắc nhẹ, tay buông cố định. |
| Nhà | stand_idle_b | 4 | 4 | Đung đưa tay lệch nhịp, đọc rõ. |
| Nhà | stand_idle_c | 3 | 4 | Tay lên ngực/vai, không ra "mút ngón" như ý đồ. |
| Nhà | stand_idle_d | 3 | 3 | Hai tay đưa ra rõ, nhưng đối xứng như tập thể dục. |
| Bếp | highchair_idle | 2 | 2 | Hai nắm tay lơ lửng trên mép khay. |
| Bếp | highchair_idle_b | 2 | 3 | "Đập khay" gần như không thấy ở góc máy. |
| Bếp | highchair_idle_c | 3 | 4 | Với tay sang bên thấy được, mắt không theo. |
| Bếp | highchair_idle_d | 2 | 3 | Nắm/mở ngón không đọc được; khác gốc rất ít. |
| Tắm | tub_idle | 3 | 3 | Tay dang, có chuyển động nhẹ. |
| Tắm | tub_idle_b | 2 | 3 | "Vỗ nước": tay không chạm nước, không có tia nước. |
| Tắm | tub_idle_c | 3 | 4 | Tay đưa lên, nhưng đầu/mắt không nhìn theo tay. |
| Thay tã | lie_idle | 2 | 2 | Gần như đứng hình. |
| Thay tã | lie_idle_b | 3 | 4 | Khua tay rõ; "đạp chân" gần như không thấy từ trên. |
| Thay tã | lie_idle_c | 3 | 3 | Tay chân cùng hạ một lúc, không ra "nắm chân". |
| Thay tã | lie_idle_d | 3 | 3 | Tay về má, nhỏ, lẫn vào má. |
| Ngủ bật đèn | lie_idle | 2 | 2 | Như bàn thay. |
| Ngủ bật đèn | lie_idle_b/c/d | 3 | 4/3/3 | Như bàn thay. |
| Ngủ tắt đèn | sleep_idle | 4 | 3 | Mắt nhắm, tay nắm trên ngực, yên — hợp giấc ngủ; nhịp thở hơi nhỏ. |
| Ngủ tắt đèn | sleep_idle_b | 3 | 4 | Rất nhỏ, khó thấy. |
| Ngủ tắt đèn | sleep_idle_c | 4 | 3 | Tay vắt cạnh đầu dễ thương; giữ hơi lâu nên giống đang vẫy. |

## Phát hiện riêng của LEAD (Codex không nêu hoặc đánh giá khác)

1. **Khay đồ ở màn Nhà che cẳng chân và bàn chân bé** (khay nằm ngang ống chân). Codex ghi "hai chân nhìn được" — LEAD chụp lại thấy bị che. DEV: hạ/thu khay, hoặc nâng camera/bé.
2. **Mắt không bao giờ chớp** ở mọi màn thức; nét mặt cố định một nụ cười. Đây là lý do lớn nhất khiến bé trông "đứng hình" dù tay có động. ART + DEV: lớp texture/morph chớp mắt và 2–3 biểu cảm.
3. **Đầu gần như không chuyển động ở 4 màn tư thế** (bếp, tắm, thay tã, ngủ): look-at/nhìn theo ngón tay chỉ chạy ở Nhà. DEV: bật look-at nhẹ (giới hạn góc) cho các màn tư thế.
4. **Màn Bếp: khay và góc máy che gần hết tay** — mọi biến thể ghế ăn trông gần giống nhau. Cần cả ART (biên độ lớn hơn, tay lên trên khay) và DEV (camera lùi/nâng nhẹ).
5. **Chữ số/biểu tượng phản ứng hiện đè lên trán/mặt** (Tâm trạng +8, núm ti, bình sữa); chữ Z khi ngủ có lúc đè lên mắt. DEV: neo trên đỉnh đầu / ở miệng / ở tay.
6. Một khung stand_idle_c bé giơ cả hai tay (có thể là phản ứng tự phát chen vào khi đang ép clip) — cần kiểm lại.

Pool tự đổi clip chạy đúng ở cả 6 trạng thái, không lặp biến thể liền nhau, không có lỗi console. LEAD đồng ý với Codex về: núm ti khoá cấp vẫn dùng được khi kéo (lỗi DEV), bếp chậm nhất (cần đo trên điện thoại thật), clip gốc nằm/ngồi gần như bất động, các chi chuyển động quá đồng bộ.
