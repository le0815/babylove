# Baby Love · Nguồn mô hình vật phẩm sơ sinh

Ngày tải và xác minh giấy phép **2026-12-03**. Tất cả file trong bảng là GLB nguồn, có URL tải và ánh xạ key trong `SOURCE.txt` của từng thư mục. Giấy phép của các mục đã tải là [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

| Key | Mẫu và file local, tính từ thư mục báo cáo | Nguồn · tác giả · giấy phép | Tam giác gốc | Phong cách và mức độ phù hợp |
| --- | --- | --- | ---: | --- |
| `milk_bottle` | [Baby Bottle](polypizza_bottles/baby-bottle.glb) | Poly Pizza · MiniPoly · [CC0](https://poly.pizza/m/JfV0hnRyAt) | 616 | Bình trắng, cổ vàng và có núm ti. Hình khối đơn giản, dễ đọc ở kích cỡ nhỏ. |
| `diaper_s` | [Diaper](grab3d_diaper/diaper.glb) | Grab3D · Grab3D · [CC0](https://grab3d.com/models/props/diaper/) | 13.524 | Tã mở, xanh pastel, có mép chun và miếng dán vàng. Thử giảm còn 4.326 tam giác. |
| `wet_wipe` | — | — | — | Chưa tìm được gói khăn ướt mềm có GLB, glTF, FBX hoặc OBJ miễn phí với CC0/public domain đã xác minh. |
| `baby_soap` | [Hand Wash Bottle](polypizza_bottles/hand-wash-bottle.glb) | Poly Pizza · MiniPoly · [CC0](https://poly.pizza/m/d4b5btUs1F) | 624 | Chai vòi bơm trắng trơn, dùng làm chai sữa tắm em bé. Có thể đổi màu pastel. |
| `rattle` | [Baby Rattle](grab3d_baby_rattle/baby-rattle.glb) | Grab3D · Grab3D · [CC0](https://grab3d.com/models/toys/baby-rattle/) | 9.326 | Vòng lục lạc gỗ và hạt màu, có quả cầu vàng họa tiết sao. Thử giảm còn 4.195 tam giác. |
| `pacifier` | [Pacifier](grab3d_pacifier/pacifier.glb) | Grab3D · Grab3D · [CC0](https://grab3d.com/models/props/pacifier/) | 9.346 | Tấm chắn hình bướm màu hồng, điểm sao trắng, vòng cầm là mesh riêng. Thử giảm còn 4.260 tam giác. |
| `vitamin_d` | [Cosmetic Glass Dropper Bottle](innerscene_glass_dropper_bottle/cosmetic-glass-dropper-bottle-30-ml.glb) | Innerscene · Innerscene · [CC0](https://www.innerscene.com/tools/library/3d-parts/cosmetic-glass-dropper-bottle-30-ml-d40b4f94) | 3.608 | Lọ thủy tinh nâu hổ phách, có bóng bóp và ống nhỏ giọt. Dáng sát yêu cầu, vật liệu thiên hiện thực. |
| `fever_syrup` | [Old Bottle](polypizza_bottles/old-bottle.glb), mẫu thay thế | Poly Pizza · MiniPoly · [CC0](https://poly.pizza/m/NxbygmpVwR) | 560 | Chai nâu có nhãn trơn. Cổ và nắp cao hơn dáng chai siro thuốc, cần chỉnh dáng và nhãn nếu dùng. |
| `warm_blanket` | [Folded Blanket](3dassets_folded_blanket/folded-blanket.glb) | 3DAssets.dev · 3D Assets · [CC0](https://3dassets.dev/assets/ski-resort-and-snow-park-folded-blanket-2697431f) | 48 | Chăn gấp nhiều lớp, màu phẳng, cạnh vuông. Nguồn ghi có dùng công cụ AI. |
| `warm_blanket` | [Towel Stacked](polypizza_towel_stacked/towel-stacked.glb), mẫu thay thế | Poly Pizza · Isa Lousberg · [CC0](https://poly.pizza/m/PqH2r2lqfc) | 180 | Chồng khăn bo tròn màu pastel, cho dáng vải mềm hơn. |
| `vaccine_hepb` | [Glass Vial 2 mL](innerscene_glass_vial_2ml/glass-vial-2-ml-with-crimp-cap.glb) | Innerscene · Innerscene · [CC0](https://www.innerscene.com/tools/library/3d-parts/glass-vial-2-ml-with-crimp-cap-721d4686) | 1.728 | Lọ nhỏ có nhãn trắng trơn và vật liệu riêng cho nắp bật. Dùng chung với BCG, tô hai màu nắp. |
| `vaccine_bcg` | [Glass Vial 2 mL](innerscene_glass_vial_2ml/glass-vial-2-ml-with-crimp-cap.glb) | Innerscene · Innerscene · [CC0](https://www.innerscene.com/tools/library/3d-parts/glass-vial-2-ml-with-crimp-cap-721d4686) | 1.728 | Cùng GLB với HepB. |
| `music_mobile` | [Hanging Baby Mobile](grab3d_mobile_hanging/mobile-hanging.glb) | Grab3D · Grab3D · [CC0](https://grab3d.com/models/toys/mobile-hanging/) | 10.424 | Treo nôi có mây, trăng và sao pastel. GLB là một mesh tĩnh, cần đặt pivot và thêm chuyển động xoay trong game. Thử giảm còn 4.378 tam giác. |

## Key còn thiếu mẫu phù hợp

- `wet_wipe` — chưa có ứng viên tải về. Các mẫu hộp khăn giấy CC0 đã xem có dáng hộp cứng.
- `fever_syrup` — có chai nâu làm mẫu thay thế. Chưa xác minh được mẫu chai siro thuốc phù hợp có thể tải dưới CC0/public domain.

## Cách đo và ghi chú về nguồn

- Đếm từ accessor của từng primitive tam giác trong GLB. Mỗi mesh trong các file đã chọn xuất hiện một lần trong scene.
- Thử giảm bốn mẫu Grab3D trong thư mục tạm bằng glTF Transform 4.5.1, dùng `weld` rồi `simplify --error 0.005`. Tỉ lệ lần lượt cho tã, lục lạc, núm ti và đồ treo nôi là 0,32 / 0,45 / 0,45 / 0,42. Các số sau giảm là phép đo hình học. Các bản giảm chưa được duyệt ngoại quan.
- Grab3D mô tả quy trình của bộ sưu tập có dùng bản nháp AI cho nhóm High Detail, sau đó chỉnh trong Blender. [Giấy phép và quy trình của Grab3D](https://grab3d.com/license/)
