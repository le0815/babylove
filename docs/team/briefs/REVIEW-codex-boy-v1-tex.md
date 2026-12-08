Bạn là người duyệt độc lập (chỉ đọc, KHÔNG sửa file, KHÔNG viết code). LEAD (Claude) muốn cùng bạn thảo luận để quyết định model bé 3D đã đạt chuẩn chưa. Trả lời bằng tiếng Việt.

## Bối cảnh
Game Baby Love (three.js, web/mobile). Mục tiêu chất lượng: đồ hoạ và cảm giác tương tác nhân vật ngang My Talking Tom, phong cách 3D mềm. Xem GDD.md §1, §9, §17 và docs/ART_3D.md (§1–§6, §13).
Bé không còn tự dựng. Pipeline hiện tại:
1. Tripo tạo bé từ ảnh mẫu (HD, khoảng 45k tam giác), Tripo texture lại, Tripo auto-rig biped.
2. Các script Blender trong assets/3d/scripts/tripo_*.py xử lý tiếp: dọn mesh, giảm lưới xuống khoảng 30k, sửa trọng số, đo độ giãn.

Màn chính: bé ngồi ghế rung, chiếm khoảng 45% chiều cao khung hình trên điện thoại dọc. Bé cũng giơ tay, nắm ngón tay người chơi và quay đầu nhìn theo. Biểu cảm mắt/miệng sẽ thay bằng lớp texture riêng, nên lỗi của mắt vẽ sẵn chỉ cần ghi nhận.

## Cần duyệt
- File: assets/3d/build/tripo/boy-v1-tex.glb (29.702 tam giác, 51 xương, chưa có clip animation).
- Ảnh mẫu đã được chủ dự án duyệt: /tmp/claude-1000/-home-max-Documents-babylove/0537409e-7bc6-4ef7-aaaf-5720eead89ce/scratchpad/tripo/boy-v1/thumb.png
- Tư thế thử (bản sửa mới nhất): assets/previews/3d/tripo/tex/poses_t6/ gồm (a) ngồi ghế rung, (b) giơ tay, (c) nắm tay, (d) quay đầu, mỗi tư thế có nhiều góc, cùng stats.json (độ giãn cạnh).
- Cận cảnh 1024²: assets/previews/3d/tripo/tex/review_t6/close_*.png và full_vs_ref.png.
- Bản trước để so: assets/previews/3d/tripo/tex/poses/, review/; và bản 14k cũ assets/previews/3d/tripo/processed/.
- Script: assets/3d/scripts/tripo_pose_test.py, tripo_fix_weights.py, tripo_skin.py, tripo_decimate.py, tripo_process.py.

Hãy MỞ VÀ XEM các ảnh (dùng công cụ xem ảnh), đừng chỉ đọc số. Nếu cần, có thể đọc file GLB để kiểm tra số liệu.

## LEAD đã tự thấy (bạn xác nhận, bác bỏ, hoặc bổ sung)
1. Ngồi ghế rung: bụng đã sạch, nhưng mặt ngoài đùi ở mép ống quần còn răng cưa (close_bouncer_hips.png).
2. Nắm tay nhìn từ mu: ngón chỉ là các gờ, đốt ngón gãy mặt, trông như một khối.
3. Giơ tay: tay xuyên vào tai, mép tay áo và cổ áo nhàu răng cưa.
4. Màu trong Blender: áo xanh tươi hơn và da cam hơn ảnh mẫu. Có thể do ánh sáng Blender khác ánh sáng game.
5. Mắt vẽ sẵn không có đốm sáng, tròng hơi lệch vào trong.

## Câu hỏi
A. Đánh giá theo từng vùng (mặt, tai, tóc, tay, chân, áo, biến dạng 4 tư thế), mỗi vùng: Đạt / Gần đạt / Chưa đạt, kèm lý do và tên ảnh làm bằng chứng. Khắt khe như người chơi nhìn cận trên điện thoại. Không được gọi lỗi là "phong cách".
B. Tổng kết: đã đủ chuẩn để ghép vào game và làm animation chưa? Nếu chưa, liệt kê việc cần làm theo thứ tự ưu tiên, ghi rõ việc nào làm bằng script, việc nào cần Tripo (tốn credit).
C. Ý kiến về 2 quyết định đang chờ:
   - (1) Thêm shape key sửa dáng `fix_arms_up` theo góc nâng vai để đạt chỉ tiêu ≤ 0,1% cạnh giãn quá 1,5 lần (hiện 0,128%), hay chấp nhận như hiện tại.
   - (2) Bỏ hẳn `fix_hip_sit`.
D. Animation: hiện mới có tư thế tĩnh. Để kết luận "animation đạt chuẩn" thì cần thêm bài thử gì (ví dụ các clip P0 trong ART_3D §6, vòng lặp thở hay nhún, chuyển tiếp giữa các tư thế, kiểm tra trong three.js thay vì Blender)? Đề xuất tiêu chí đo cụ thể.
E. Bạn có thấy rủi ro lớn nào trong cách làm (Tripo cộng script sửa) không? Có hướng nào rẻ hơn mà tốt hơn không?
