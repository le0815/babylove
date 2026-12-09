# Baby Love 3D — Hướng dẫn mỹ thuật (Art Bible)

> Trạng thái: **BẢN NHÁP (2026-11-30), chờ duyệt** cùng GDD v2.0. Người sở hữu: PIXEL (art) + LEAD.
> Áp dụng cho mọi tài nguyên 3D. Gameplay: [GDD.md](../GDD.md) §8–9. Kỹ thuật: [TECH_3D.md](TECH_3D.md).

## 1. Phong cách
- **Chibi 3D kiểu đồ chơi vinyl/đất nặn:** khối tròn mềm, ít cạnh sắc, bề mặt mịn, không chi tiết vi mô (lỗ chân lông, nếp vải nhỏ).
- **Giữ bản sắc mẫu A (2D):** mắt tròn to, má hồng, mặt nhìn thẳng; bé gái: tóc mái lượn sóng, 2 túm buộc nơ, nơ hồng đỉnh đầu, mi cong, váy xoè viền ren; bé trai: như mẫu A. Ảnh chuẩn: `assets/previews/char_baby_*_newborn_idle_happy_x4.gif`.
- **3D mềm (chủ dự án chốt 2026-11-30, thay cho toon 3–4 dải):** đổ bóng mượt kiểu "wrap lighting", phía tối ngả ấm/tím theo bảng màu thay vì xám; **rim light** mềm quanh viền nhân vật; **mắt bóng** (nhãn cầu riêng, đốm phản chiếu); AO mềm nướng vào vertex colour `AO`; **bóng tiếp xúc giả** (blob) dưới bé. Mục tiêu chất lượng: ngang game thú ảo hàng đầu (tham khảo kỹ thuật: docs/REFERENCE_MTT_VISUALS.md) nhưng nhân vật/hình ảnh hoàn toàn của Baby Love.
- **Màu:** lấy từ `assets/palette.hex` (32 màu pastel). Màu nền texture (base color) **chỉ dùng màu trong bảng**; dải sáng/tối do shader tạo. Mỗi vật liệu ≤ 3 màu chính.
- **Viền:** không dùng viền (đổi 2026-11-30). Nếu sau này cần viền cho đạo cụ nhỏ, viền phải **cùng tông đậm**, không đen.
- **Không:** phong cách hiện thực, da người chân thực, ánh kim loại PBR mạnh, máu, kim tiêm nhọn, hình ảnh gây sợ.

## 2. Tỉ lệ và kích thước
Đơn vị Blender: mét, +Z lên (xuất glTF tự đổi sang +Y). Gốc toạ độ bé ở giữa đáy (điểm tiếp xúc), mặt nhìn về −Y Blender (+Z glTF).

| Giai đoạn | Chiều cao tư thế chuẩn | Tỉ lệ đầu/cơ thể | Tư thế chuẩn khi dựng (bind pose) |
|---|---|---|---|
| Sơ sinh `newborn` | 0,50 m | 1 : 2 | ngồi thẳng chữ A, mặt về −Y (đổi 2026-11-30); tư thế ngồi ghế rung = clip `pose_bouncer`, nằm nôi = `pose_bassinet` |
| Nhũ nhi `infant` | 0,65 m | 1 : 2,3 | đứng chữ A (tư thế ngồi là clip `pose_*`, không dựng sẵn) |
| Mầm non `toddler` | 0,85 m | 1 : 2,6 | đứng chữ A |

Đồ vật cầm tay: tỉ lệ thật phóng 1,3× để đọc rõ trên màn nhỏ (bình sữa cao ~0,2 m).

## 3. Ngân sách mô hình
| Loại | Tam giác | Vật liệu | Texture (base color) | Ghi chú |
|---|---|---|---|---|
| Bé (mỗi giai đoạn, gồm tóc + trang phục) | ≤ 30 000 | ≤ 3 | 1 × 2048² (texture Tripo) | 1 skinned mesh nếu được; tóc/trang phục trai-gái là mesh riêng bật/tắt |
| Tay người lớn cách điệu | ≤ 2 000 | 1 | dùng chung atlas đạo cụ | skinned, 6 xương |
| Phòng (toàn bộ, tĩnh) | ≤ 40 000 | ≤ 4 | 1–2 × 1024² + lightmap 1024² (ngày) + 1024² (đêm, chỉ Phòng ngủ) | gộp mesh theo vật liệu |
| Đạo cụ tương tác (đèn, vòi sen, chậu…) | ≤ 3 000 mỗi cái | dùng chung | atlas đạo cụ 1024² | collider `hit_*` riêng |
| Vật phẩm (bình sữa, bỉm…) | ≤ 1 500 mỗi cái | 1 (chung) | atlas vật phẩm 1024² cho cả bộ | đọc được ở 64 px trên màn |
| Hạt (bọt, nước, Zzz, sao) | quad | 1 | atlas hạt 512² | |

- Ngân sách bé: 14 000 tam giác (chốt 2026-12-01), **nâng lên 30 000 ngày 2026-12-02** (chủ dự án duyệt) để giảm lưới Tripo 45k mà không gãy mảng thân áo và vẫn giữ ngón tay. Mỗi khung hình chỉ có một bé; tổng khung hình vẫn ≤ 80k.
- Mỗi `.glb` sau tối ưu: bé ≤ 1,5 MB, phòng ≤ 1,5 MB, bộ vật phẩm một giai đoạn ≤ 1 MB.
- Không quá 65 535 đỉnh mỗi mesh. Tránh tam giác dài mảnh và chi tiết nhỏ hơn ~4 px trên màn 360 px.

## 4. Bộ xương chuẩn (dùng chung 3 giai đoạn)
Tên xương cố định (code tìm theo tên):
```
root
└ hips
  ├ spine → chest → neck → head
  │   head ├ jaw            (há miệng lớn khi khóc/ăn, phối hợp morph)
  │        ├ eye_L, eye_R   (xoay nhìn; tuỳ chọn nếu dùng morph look_*)
  │        ├ hair_*         (tóc/túm tóc lắc lư: 1–2 xương mỗi túm)
  │        └ mouth          (empty/xương neo cho đồ ăn bay tới)
  ├ shoulder_L → upperarm_L → forearm_L → hand_L → finger_L → finger_index_L, finger_middle_L, finger_ring_L, finger_pinky_L
  │                                                 └ thumb_L
  ├ shoulder_R → … (đối xứng)
  ├ thigh_L → shin_L → foot_L
  └ thigh_R → shin_R → foot_R
```
- ≤ 40 xương; ≤ 4 ảnh hưởng mỗi đỉnh.
- Ngón tay (A3.0c): `finger_L/R` là xương khớp đốt bàn (gập đốt gần của cả bốn ngón quanh đường khớp), mỗi ngón có một xương `finger_<index|middle|ring|pinky>_L/R` từ khớp giữa đến đầu ngón; `thumb_L/R` gập ngón cái. Nắm tay = clip `grasp`.
- Empty gắn xương bắt buộc: `mouth`, `hand_L_grip`, `hand_R_grip`, `head_top` (Zzz, sao), `belly_center`.
- **Hit-zone** (mesh đơn giản, đặt tên `hit_<zone>`, gắn xương, ẩn khi render): `hit_head`, `hit_cheek_L`, `hit_cheek_R`, `hit_chest`, `hit_belly`, `hit_hand_L`, `hit_hand_R`, `hit_foot_L`, `hit_foot_R`. Dạng cầu/capsule thấp poly (≤ 64 tam giác).

## 5. Morph target khuôn mặt (shape keys)
Tên cố định, giá trị 0–1, tất cả giai đoạn có đủ bộ P0:

| Morph | Ưu tiên | Mô tả |
|---|---|---|
| `blink` | P0 | nhắm hai mắt (chớp) |
| `blink_L`, `blink_R` | P1 | nhắm từng mắt |
| `eyes_happy` | P0 | mắt cười cong ^ ^ |
| `eyes_sleepy` | P0 | mí sụp 50% |
| `eyes_closed` | P0 | nhắm thư giãn khi ngủ (khác `blink` ở mí dưới) |
| `eyes_wide` | P2 | mở to (sợ, ngạc nhiên) |
| `smile` | P0 | cười khép miệng |
| `smile_open` | P0 | cười há miệng |
| `frown` | P0 | môi trễ (buồn) |
| `pout` | P0 | mếu/bĩu môi |
| `cry` | P0 | miệng khóc vuông, má đẩy lên |
| `mouth_open` | P0 | há (ngáp, đón thìa) |
| `mouth_o` | P1 | chữ O |
| `mouth_suck` | P0 | chu môi bú |
| `chew` | P0 | nhai (dùng lặp 0↔1) |
| `brows_sad` | P0 | lông mày chữ bát |
| `brows_up` | P1 | nhướn mày |
| `cheek_squish_L`, `cheek_squish_R` | P1 | má lún vào khi bị chạm |
| `look_L`, `look_R`, `look_U`, `look_D` | P1 | đồng tử dịch (nếu không dùng xương mắt) |

- Xuất kèm **normal** của morph; không cần tangent.
- Tổng morph mỗi bé ≤ 24.
- Má đỏ (ốm), vệt bẩn, nước mắt: **không** dùng morph — dùng lớp texture/hạt (§7).

## 6. Hoạt ảnh (clip xương)
Tên clip = key hoạt ảnh trong GDD §9 (`snake_case`), mỗi clip một NLA strip/Action trong Blender, xuất tất cả.

| Clip | Thời lượng | Lặp | Ghi chú |
|---|---|---|---|
| `idle` | 3–4 s | có | thở; chỉ thân, không đụng morph mặt |
| `yawn` | 2 s | không | |
| `look_around` | 3 s | không | |
| `wave_arms` (sơ sinh) / `crawl_wiggle` (nhũ nhi) / `kick` (mầm non) | 2 s | không | |
| `laugh` | 1,5 s | không | |
| `giggle` | 1,5 s | không | co người, chân co |
| `cry` | 2 s | có | run vai |
| `eat` | 2 s | không | bú/nhai; có biến thể `eat_spoon`, `eat_hold` |
| `refuse` | 1,2 s | không | lắc đầu 2 lần |
| `sleep` | 4 s | có | thở chậm |
| `sleep_stir` | 1,5 s | không | |
| `wake` | 2 s | không | dụi mắt, vươn vai |
| `pet` | 1,5 s | có | nghiêng đầu |
| `bath` | 2 s | có | vẫy nước |
| `soothe` | 2 s | có | |
| `hungry` | 2 s | có | mút tay |
| `sick` | 3 s | có | |
| `celebrate` | 2 s | không | |
| `scared` | 1,5 s | không | |
| `grasp` | 1 s | không | nắm tay thật (khớp bàn + từng ngón + ngón cái): nắm ở khung 9, giữ đến 22, thả ở 30 |
| tư thế phòng: `pose_bassinet`, `pose_tub`, `pose_changing`, `pose_highchair`, `pose_playmat`, `pose_held` | 1 khung | — | clip 1 khung dùng làm lớp nền cho từng phòng |

- 30 fps, nén `resample` khi xuất. Khung đầu và cuối của clip lặp phải trùng nhau.
- Hoạt ảnh nhấn mạnh **squash & stretch** và đường cong mềm (ease in/out); tránh chuyển động cứng tuyến tính.
- Clip chỉ chứa track xương; nếu một clip cần morph (vd `cry`), ghi trong cột ghi chú và báo DEV.

### 6.1 Clip của bé Tripo boy-v1 (`char_baby_boy_newborn_tripo_v1.glb`)

Phản ứng chạm là clip **additive** `react_<key><hậu tố tư thế>`, khung 0 là identity (trừ vòng giữ `pet`/`cry`/`bottle`). Hậu tố: đứng không có, `_seat` (ghế ăn, chậu), `_tub`, `_lie` (bàn thay tã), `_sleep` (nôi).

**Thêm ở A5.M1 (2026-12-09), DEV nối vào code ở T5.M2:**

| Clip | Nền tham chiếu | Ghi chú |
|---|---|---|
| `react_laugh_sleep`, `react_giggle_sleep`, `react_pet_sleep`, `react_soothe_sleep`, `react_refuse_sleep`, `react_cry_sleep`, `react_kick_sleep` | `bassinet_idle` | Phản ứng trong nôi, cộng thẳng lên `bassinet_idle`. Không cần blend về khung 0 của `lie_idle` nữa. `pet`/`cry` là vòng giữ như bản `_lie`. |
| `react_yawn_sleep` (giữ tên) | `bassinet_idle` | Trước đây làm trên `sleep_idle`, nay làm lại trên `bassinet_idle`. |
| `react_kick_L`, `react_kick_R` | `lie_idle` | Đá một chân: chân được chạm đá 3 lần, chân kia chỉ cựa (20 %). |
| `react_kick_L_seat`, `react_kick_R_seat` | `highchair_idle` | Ghế ăn và chậu (như `react_kick_seat`). |
| `react_kick_L_sleep`, `react_kick_R_sleep` | `bassinet_idle` | Trong nôi. |

Tên chân đá theo mẫu `react_kick_<L\|R><hậu tố kick>`, với hậu tố như `kickSuffixes` (nằm: không có, ghế/chậu: `_seat`, nôi: `_sleep`). Khi đứng chưa có bản một chân, dùng `react_kick_stand`.

`highchair_idle` (cùng tên) nay là bản retarget từ Meshy `anim_highchair_idle` (lọc thông thấp 6 Hz, khoá hông ±10°, ngón tay lấy từ bản Blender). `highchair_idle_b/_c/_d` vẫn là bản Blender.

Toàn bộ clip Blender dựng lại bằng `assets/3d/scripts/a5m1_rebuild.sh` (xem `assets/previews/3d/motion-fix-A5M1/REPORT.md`). Từ A5.M1: idle (cả `_b/_c/_d`) giới hạn 108 °/s mỗi chuỗi xương và lưu dày (sai số tỉa 0,08°); trọng số skin của bé lưu dạng byte chuẩn hoá, UV dạng short chuẩn hoá (`quantize_skin.mjs`) để vừa 1,7 MB.

## 7. Texture và hiệu ứng bề mặt
- **Base color atlas** 1024² cho bé (mặt, thân, tóc, trang phục); vùng mặt chiếm ≥ 25% atlas.
- **Lớp bẩn:** texture xám 512² (mask) cho 3 mức bẩn, shader trộn theo Vệ sinh (GDD §8.3.4).
- **Má đỏ ốm:** mask vùng má trong cùng texture bẩn (kênh khác).
- **Đổ bóng:** do shader 3D mềm trong three.js (không còn gradient toon). AO nướng vào vertex colour `AO` (bé và phòng).
- Không dùng normal map cho bé; mắt dùng vật liệu riêng `baby_eye` (bóng).
- Xuất texture PNG sRGB; pipeline chuyển sang KTX2 (ETC1S) tự động.

## 8. Phòng
- Mỗi phòng một `.blend` → `room_<key>.glb`. Camera ưu tiên khuôn mặt bé: bé ~45% chiều cao khung (không còn yêu cầu thấy ~3 × 3 m sàn). Phòng ngủ có ghế rung (`anchor_baby`) và nôi (`anchor_bassinet`, camera ngủ `cam_sleep` tuỳ chọn).
- Bắt buộc có: `cam_main` (camera, FOV dọc 35–40°), `anchor_baby`, `anchor_tray`, các `anchor_*`/`hit_*` của đạo cụ (`hit_lamp`, `hit_shower`, `hit_fridge`, `hit_toy_shelf`, `hit_medicine_cabinet`), cửa sổ `window_main` (để hiện thời tiết sự kiện).
- Phòng tắm thêm `cam_changing` (bàn thay tã). Phòng ngủ thêm lightmap đêm.
- Bố cục phải để trống vùng HUD trên (0–13% chiều cao khung) và khay + nav dưới (78–100%) — không đặt chi tiết quan trọng ở đó.
- Ánh sáng nướng sẵn trong Blender (Cycles bake) vào lightmap; ánh sáng động trong game chỉ để chiếu bé.

## 9. Vật phẩm
- Mỗi vật phẩm một object trong `items_<stage>.glb`, tên = key vật phẩm (`milk_bottle`, `diaper_s`…).
- Gốc toạ độ ở điểm cầm/điểm chạm miệng; với đồ ăn: đầu ăn hướng +Y glTF.
- Biểu tượng cửa hàng sinh tự động từ mô hình (TECH_3D §9) — không vẽ icon riêng.

## 10. Đặt tên file
| Loại | Mẫu | Ví dụ |
|---|---|---|
| Bé | `char_baby_<gender>_<stage>.glb` | `char_baby_girl_newborn.glb` |
| Phòng | `room_<key>.glb` | `room_bathroom.glb` |
| Vật phẩm | `items_<stage>.glb` | `items_newborn.glb` |
| Đạo cụ dùng chung | `props_<group>.glb` | `props_adult_hand.glb` |
| Hạt | `fx_atlas.ktx2` | |
| Nguồn | `assets/3d/src/<cùng tên>.blend` | |

## 11. Xuất từ Blender
- glTF Binary (.glb); Include: Selected/Visible, Custom Properties, Cameras (phòng), không Lights.
- Transform: +Y Up; áp dụng mọi modifier trừ Armature; scale 1.
- Mesh: UV, Normals, Vertex Colors (nếu dùng lightmap đỉnh); **không** Tangents.
- Animation: tất cả Actions, Shape Keys + Shape Key Normals, Skinning; sampling 30 fps; Group by NLA track.
- Sau xuất chạy `npm run assets:3d` (gltf-transform, TECH_3D §9) và `npm test` (kiểm tên xương/morph/clip/empty bắt buộc).

## 12. Duyệt
- Xem trước để duyệt: video quay vòng 360° (turntable) 6 giây + ảnh 3 góc (trước, ¾, bên) cho mỗi mô hình, cùng ảnh trong cảnh phòng ở 360×640 và 390×844; đặt ở `assets/previews/3d/` (không đưa vào build).
- Thứ tự duyệt: blockout (khối thô, tỉ lệ) → mô hình hoàn chỉnh + màu → rig + morph (ảnh từng biểu cảm) → clip P0.
- Bé luôn duyệt cùng phòng thực tế (ánh sáng phòng ảnh hưởng toon shading).

## 13. Công cụ làm mô hình (chủ dự án chốt lại 2026-12-01: **bên thứ ba**)
> **Quyết định mới (2026-12-01, thay cho cách A):** không tự dựng mô hình nữa.
> - **Bé:** tạo bằng **Tripo** (HD v3.1, texture 2K, `face_limit` 14000), dáng chữ A, rồi auto-rig `biped` (78 khớp, có xương từng ngón tay và `L_Eye`/`R_Eye`, chung cho cả 10 kiểu). File gốc nằm ở `assets/3d/source/tripo/<giới>-<kiểu>.glb`; mô tả (prompt) và ID nằm trong `results.json`/`rig.json` cùng thư mục.
> - **Phòng và đồ vật:** lấy từ thư viện CC0 (Kenney, Poly Haven, Quaternius). Món nào lệch phong cách thì tạo bằng Tripo. Mọi file bên ngoài đều ghi nguồn và giấy phép vào `assets/LICENSES.md`.
> - **Biểu cảm:** đổi bằng texture mắt/miệng (atlas + dịch UV), không dùng morph. Vì vậy các yêu cầu morph ở §5 hết hiệu lực với bé Tripo.
> - **Vai trò của Blender:** chỉ còn xử lý file (đổi tên hoặc bớt xương, chuẩn hoá chiều cao, `hit_*`, empty, gắn lớp biểu cảm, clip). Không dựng hình.
> - Phần dưới đây giữ làm lịch sử và hướng dẫn chạy Blender.

### 13.1 Cách chạy Blender (đã kiểm tra 2026-11-30)
- Blender **5.3**, cài qua flatpak (`org.blender.Blender`), có quyền đọc ghi toàn máy.
- Chạy không giao diện: `flatpak run org.blender.Blender -b --factory-startup -P assets/3d/scripts/<tên>.py -- --out <thư mục>`.
- Script Python trong `assets/3d/scripts/` là **nguồn gốc** của mô hình: chạy lại script phải ra cùng `.blend` + `.glb` + ảnh duyệt. Sửa mô hình = sửa script, không sửa tay file `.blend`.
- Mỗi script in ra số đỉnh, tam giác, xương, morph, clip và `assert` theo ngân sách §3.
- Engine render ảnh duyệt: EEVEE (`BLENDER_EEVEE` trong 5.x). Ảnh toon xem trước dùng Shader to RGB + color ramp và viền inverted hull; vật liệu khi xuất `.glb` là Principled đơn giản (shader toon thật nằm trong three.js).
- Render và xuất file thẳng vào worktree của task (ổ cục bộ, không còn FUSE).

### 13.2 Các cách đã cân nhắc
| Cách | Ai thao tác | Hợp với | Giới hạn |
|---|---|---|---|
| **A. Blender chạy bằng script (headless, Python API)** | Claude viết script dựng mesh, xương, trọng số, shape key, vật liệu, xuất `.glb`, render ảnh xem trước để tự kiểm và sửa | blockout, phòng, đạo cụ, vật phẩm, rig + xuất file, ảnh duyệt | bé dựng bằng script trông "đồ chơi khối" — hợp phong cách nhưng khó đạt độ tinh của nghệ sĩ điêu khắc tay |
| **B. AI tạo 3D từ ảnh (vd Meshy, Tripo, Rodin)** | chủ dự án (tài khoản riêng) hoặc Claude gọi API bằng khoá của chủ dự án, từ ảnh mẫu A | hình dáng hữu cơ của bé nhanh | lưới rối, ánh sáng nướng vào texture, không có xương/biểu cảm → vẫn cần bước A để dọn và rig; gửi ảnh mẫu A ra dịch vụ ngoài |
| **C. Dựng thẳng bằng code three.js** (khối cầu/capsule) | Claude | spike M3D-0 khi chưa có Blender | phong cách bị giới hạn; không dùng cho bản cuối |
| **D. Nghệ sĩ 3D thuê ngoài** | người ngoài | chất lượng nhân vật cao nhất | chi phí, phụ thuộc người khác |

**Đề xuất:** A làm nền cho mọi tài nguyên; thử song song A và B cho bé ở M3D-0 rồi chọn bản đẹp hơn; D chỉ khi cả hai chưa đạt.
**Đề xuất kèm theo:** biểu cảm mặt dùng **texture mắt/miệng đổi theo trạng thái** (vẽ 2D, ghép lên mặt 3D) thay cho phần lớn morph ở §5; chỉ giữ morph `mouth_open`, `cheek_squish_L/R`, `blink`. Cách này dễ làm bằng script, đọc rõ trên màn nhỏ, hợp toon chibi.
