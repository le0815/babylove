# Review hoạt ảnh lần 3 — ART (offline, Blender, góc 3D)

Bảng từng clip: `data/clip_scores.json` (96 dòng). Số liệu đầy đủ: `data/metrics.json`. Sheet nhiều góc: `sheets/`; video quay vòng: `videos/`; dải gai: `strips/spike_*.png`; đường cong 8 clip tệ nhất: `plot_angular_speed_worst.png`; script: `scripts/`.

## Kết luận
Cả hai bộ chưa đạt. Nguồn giật số 1 là **IK flip cánh tay trong dữ liệu Blender** (raw 1 700–5 200°/s). **Sanitizer runtime** che lỗi bằng cách biến flip thành vòng vặn đều ~350°/s và lệch tư thế tới 178°; nó cũng cắt Meshy ở 360°/s, và head clamp đổi đầu tới 50°. Sai hướng nặng nhất nằm ở Meshy (laugh_tub úp mặt, giggle/kick_stand quay lưng, stand_idle nhìn sàn, *_lie lăn nghiêng). Pipeline tối ưu vô can. Giữ `false` làm mặc định; bếp dùng `meshy_highchair_idle`.

Điểm trung bình: Blender idle 2.4, Blender phản ứng 2.1, Meshy-all 2.2, chuỗi nôi cả hai bộ 2.5.

## Phương pháp
- Mọi clip đọc thẳng từ GLB trong `public/` (giải meshopt và int16 normalized), qua đúng `sanitizeAnimationClip()`, rồi tính bằng `THREE.AnimationMixer` thật ở 60 fps, ghép như `TripoClips`: additive tham chiếu khung 0 hoặc identity (pet/cry/bottle held), fade 150/300 ms; bottleBase và lieBase; Meshy override fade 220 ms, chuỗi nôi crossfade 0.25 s.
- Đo: ω từng xương, dW (bước nhảy vận tốc mỗi khung), hướng đầu/ngực so với phòng và camera, seam, key thưa, đổi dấu quaternion, trôi hông, swing/twist, khớp tư thế. So ba bản raw / game / build.
- Tư thế đã tính được bake rồi render trong Blender (Workbench) trong phòng thật theo `screens.ts` (anchor, scale 0.86): sheet 7 góc × 8 thời điểm, video orbit 360°, spike strip 30 fps.
- Giới hạn: chưa gồm look-at, spring, thở, secondary3d (thuộc phần Codex); mắt nhắm là texture runtime; nước ẩn; song nôi và tủ bếp che một số góc; video 15 fps.

## Xác minh dữ kiện LEAD
- Key thưa: **đúng**. Đầu stand 3.7 key/s, highchair 4.0 (không phải 7), lie 3.2, bassinet 2.8, sleep 0.8. Bản build/ thưa y hệt, nên thưa từ lúc tác giả làm clip, không do resample.
- STEP: **đều hằng**, trùng rest của rig game, vô hại.
- resample: xoá tới 90% key Meshy nhưng lệch ≤1.06° (Blender) / ≤0.22° (Meshy).
- Meshy: 30 fps, 153 channel, nhưng chỉ 22 kênh động (không có Neck, ngón tay đứng yên).

## Sai hướng
- **D1** meshy_laugh_tub: pitch −70°, úp mặt xuống chậu (sheet t≈2.73 s).
- **D2** meshy_giggle_stand: thân xoay 45–60°, yaw đầu 51°.
- **D3** meshy_kick_stand: ngực −51°.
- **D4** meshy_refuse_stand: quay đầu 43° và giữ.
- **D5** meshy_stand_idle: nhìn sàn −14…−24° suốt clip.
- **D6** meshy soothe/kick/laugh_lie: lăn nghiêng trên bàn thay tã, hông nảy 34 mm.
- **D7** meshy_laugh_highchair: ngửa nhìn trần 61°.
- **D8** meshy_fall_asleep: thân lăn sang bên.
- **D9** meshy_tub_idle: đầu quét ±28°.
- **D10** Blender refuse_lie: cằm gập rồi ngửa trong 2 khung (đầu 361°/s).
- **D11** meshy_refuse_seat: yaw đầu −50°.
- **D12** Blender: trục tay lật 90–165° rồi về. Không có quay vòng dài 300° vì three.js slerp theo đường ngắn.
- Root/hông: Blender đặt đúng anchor; Meshy trôi 4–35 mm. Phản ứng và look-at kéo ngược nhau: chưa kiểm offline (rủi ro: refuse quay ±40–50° trong khi look-at giới hạn 20°).

## Giật
- **G1** IK flip dữ liệu Blender: mọi react_laugh* và react_giggle*, react_refuse_lie, react_yawn_lie, react_yawn_sleep, react_wake, fall_asleep, wake_up, lie_idle_c, lie_idle_d (xương tay xoay 87–165° trong một key 1/30 s). highchair_idle* búng cẳng tay trái 5 lần mỗi vòng (671°/s raw).
- **G2** Sanitizer (`maxDegPerSec` 360): biến flip thành vòng vặn đều ~350°/s kéo dài 0.3–0.5 s, đổi tư thế tới 178° so với nguồn, cắt mọi chuyển động tay nhanh của Meshy ở đúng 359°/s; head clamp Meshy (26° so với khung 0) đổi đầu tới 50° và sinh gai 281°/s.
- **G3** Key thưa LINEAR: vận tốc bậc thang, trông máy móc.
- **G4** Meshy rung tần số cao: 250–1 460 gai mỗi clip; meshy_sleep_idle run tay 100–340°/s khi ngủ.
- **G5** Chuyển clip: lieBase trên nôi (phản ứng *_lie blend về khung 0 của lie_idle) đẩy pet/soothe/laugh lên 460–1 417°/s, trong khi trên bàn thay tã thì mượt; phản ứng Meshy bắt đầu lệch 26–38° so với idle mà chỉ fade 220 ms; meshy_lie_idle → meshy_lie_var lệch 98° (R_Forearm) qua crossfade 0.55 s; cuối chuỗi Meshy lệch 6.4°.
- **G6** Seam tốt (≤0.9° ở mọi idle), trừ react_cry_tub (vận tốc cẳng tay phải nhảy 331 → 96°/s).
- **G7** Pipeline tối ưu vô can.

## Top 10
1. IK flip Blender.
2. Sanitizer chữa triệu chứng.
3. meshy_laugh_tub úp mặt.
4. lieBase trên nôi.
5. highchair_idle búng tay.
6. Meshy xoay thân rời camera.
7. meshy_stand_idle nhìn sàn.
8. Meshy rung, kể cả khi ngủ.
9. Vào/ra phản ứng Meshy lệch 26–38°, pool lie 98°.
10. Idle Blender key thưa LINEAR.

## Hướng sửa
**Dữ liệu Blender (ART, `tripo_reactions.py`, `tripo_sleep.py`, `tripo_poses.py`):**
1. Bake IK→FK từng khung với pole cố định, kèm bước flip-repair (bước key >25° trong 1/30 s thì giải lại).
2. Idle: dùng Bezier, xuất sampled 30 fps.
3. Sửa 5 key cẳng tay T của highchair (0.47/2.47/2.8/3.13/4.67 s).
4. Tạo `react_*_sleep` additive so với bassinet_idle, rồi bỏ lieBase.
5. Thêm test asset (cần LEAD duyệt): tay ≤400°/s, đầu ≤250°/s, idle/sleep ≤120°/s, seam ≤1°.

**Code runtime (DEV, cần LEAD duyệt):**
6. Sanitizer: chỉ báo lỗi, hoặc nâng lên 720°/s; bỏ head clamp theo khung 0.
7. lieBase fade ≥500 ms, chỉ blend tay.
8. `fullBodyReactionMs` 220 → 350–400 ms.

**Dữ liệu Meshy (ART, `meshy_retarget.py`):**
9. Lọc thông thấp ~6 Hz; khoá yaw/roll Pelvis ±10°; cộng offset pitch đầu cho stand_idle.
10. Blend 0.3 s đầu/cuối mỗi phản ứng về tư thế idle; bỏ hoặc sửa meshy_lie_var.
11. Gỡ meshy_laugh_tub khỏi `meshyReactions.tub`.

**Cấu hình trước mắt (cần LEAD quyết):** giữ `false`; bếp dùng `meshy_highchair_idle`; nôi dùng `sleep_idle`/`sleep_idle_b`. Tạm không dùng `fall_asleep`/`wake_up` Blender; nếu bắt buộc phải có chuyển cảnh thì `meshy_wake_up` ít lỗi hơn.

## Ghi chú môi trường
Blender flatpak cần thêm `--filesystem=/root/babylove` vào lệnh `flatpak run`, vì sandbox không thấy `/root`.
