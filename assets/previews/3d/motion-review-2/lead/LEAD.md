# QA chuyển động lần 2 — LEAD (Claude)

Bản `feat/four-screens` @ 3498140, Chrome headless SwiftShader 390×844. Ép từng clip idle bằng `playIdle`, mỗi clip 8 khung. Chạm thật bằng chuột ở Nhà, lấy khung theo mốc thời gian bằng CDP screencast (~30 khung/giây). Báo cáo độc lập của Codex astra: [../codex/REPORT.md](../codex/REPORT.md).

## Kết luận: CHƯA ĐẠT (trùng kết luận của Codex)

| Lỗi chủ dự án nêu | Kết quả |
|---|---|
| (a) Ngủ giơ tay | Đã hết: hai tay đặt trên ngực/bụng (S_dark.jpg). |
| (b) Tay chìa ra trước ở mọi màn | Đã hết: Nhà tay buông theo thân; chậu và bàn thay tã tay mở sang hai bên (S_home, S_tub, S_lie). |
| (c) Chạm thân thì đầu/chân bị bẻ | Đã hết: không còn méo khi chạm (V_touch.jpg). |
| (d) Tay cố định một góc | Đã hết phần lớn: 3–4 tư thế tay mỗi màn. |

## Điểm chặn

1. **Mặt không có biểu cảm.** Cười, khúc khích, khóc đều giữ một nét mặt mỉm cười; khóc chỉ thêm giọt nước mắt. Mô hình Tripo không có shape key hay atlas mắt/miệng.
2. **Phản ứng chạm gần như chỉ có hạt.** Chạm đầu, má, ngực, bụng: chỉ có sao hoặc tim, cơ thể đứng yên. Chạm chân (`kick`): chân không nhấc. Chỉ `grasp` có clip thật (tay vươn ra nắm). Nguyên nhân: các phản ứng là lớp xoay xương thủ tục; lớp này đã tắt trên rig Tripo ở T4.5 vì làm bẻ khớp, và chưa có clip thay thế.
3. **Màn tư thế không phản ứng khi chạm** (bếp, chậu, bàn thay tã, nôi): trong code, chạm chỉ được xử lý ở màn Nhà.
4. **Chuyển trạng thái bị giật:** tắt đèn thì mắt nhắm ngay trong khoảng 0,1 s; bật đèn thì mắt mở ngay, không có ngáp, dụi mắt hay vươn vai.
5. **Bú bình:** bình tự bay tới miệng, tay không đỡ, miệng không mút.
6. **Idle biên độ nhỏ:** clip nền `stand_idle`, `lie_idle` và `highchair_idle` gần như đứng yên ở kích thước chơi.
7. **Nhìn theo ngón tay** khó nhận ra.

Khớp vai, khuỷu, háng nhìn từ góc máy game không thấy giãn da (close_joints.jpg).
