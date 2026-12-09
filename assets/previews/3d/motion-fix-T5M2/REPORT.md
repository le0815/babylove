# T5.M2 — Nối clip Blender và kiểm tra trong game

Đối chiếu bản T5.M1 `b76b15b` với working tree trên `47f42ba`. Mặc định là Blender (`?meshy=false`). GLB và script Blender giữ nguyên theo A5.M1. DEV chưa commit.

## Runtime và test asset

- Nôi chọn `react_<key>_sleep` và cộng phản ứng lên idle đang chạy. Với Blender, nền là `bassinet_idle` và các biến thể của nó. Đã gỡ action, cache và fade dành cho lớp bù `lie_idle`. `wave_arms` ở nôi cũng dùng `react_giggle_sleep`, còn `react_wake` dùng từ tư thế ngủ.
- Hàm thuần `resolveReactionClip` nhận vùng chạm và ưu tiên hậu tố `L/R`. Ghế ăn và bồn dùng `_seat`, bàn thay tã dùng tên trần, nôi dùng `_sleep`. Blender khi đứng dùng `react_kick_stand`. `meshy=all` tiếp tục chọn phản ứng Meshy ở những tư thế đã cấu hình override.
- Blender trả về clip nguồn nguyên vẹn. Bản dev đo tốc độ giữa các key và seam, rồi ghi `console.warn` nếu vượt ngưỡng. Bộ Meshy tiếp tục làm sạch track vị trí, quaternion và giới hạn góc đầu như trước. `lie_idle_d` rời pool bàn thay tã.
- Test asset tải GLB bằng `GLTFLoader` và Meshopt, lấy mẫu quaternion cục bộ bằng `AnimationMixer` ở 60 Hz. Test duyệt clip idle, gesture và chuyển ngủ theo contract, rồi duyệt clip phản ứng mà resolver chọn cho mọi tư thế và vùng chân. Phản ứng additive được đo ở trọng số 1 trên nền tham chiếu của ART. Seam của phản ứng giữ vòng được so ở cùng pha idle để cô lập mối nối.
- Ngưỡng **tay ≤400°/s, đầu ≤250°/s, các khớp thân trong idle và ngủ ≤120°/s, seam ≤1°** dùng chung từ config. Tốc độ tay và thân theo phạm vi A5.M1, trừ các đốt ngón tay. Seam được kiểm cả ở ngón. Lượt kiểm thêm tốc độ ngón ghi nhận `highchair_idle_b` tới 171,35°/s và `tub_idle_b` tới 155,07°/s. Hai clip vẫn dùng trong pool theo phạm vi duyệt của ART.

## Đo trong game ở 60 Hz

Harness Review 3 dùng đồng hồ cố định, cùng save và 20 khung idle trước phản ứng. Đơn vị là độ mỗi khung, lấy đỉnh trên vai, cánh tay, cẳng tay và bàn tay. Cửa sổ 380 ms có 22 bước đủ và cửa sổ 550 ms có 33 bước. Ở các lượt khóc ngoài nôi, tắt lớp secondary cho cùng kết quả trong 380 ms đầu đến hai chữ số thập phân. Cảm ứng chân dùng click Playwright qua raycast và xác nhận collider thật.

| Tình huống | Cửa sổ | `false` trước → sau | `true` trước → sau | `all` trước → sau |
| --- | --- | --- | --- | --- |
| Khóc ghế ăn | 380 ms | 5,91 → 1,51 | 5,91 → 1,51 | 3,20 → 3,20 |
| Khóc trong bồn | 380 ms | 2,09 → 2,99 | 2,09 → 2,99 | 4,31 → 4,31 |
| Khóc ở Nhà | 380 ms | 2,57 → 2,85 | 2,57 → 2,85 | 5,70 → 5,70 |
| Khóc ở nôi | 550 ms | 9,25 → 2,51 | 8,26 → 2,60 | 8,26 → 2,60 |
| Cười ở nôi | 550 ms | 9,91 → 2,53 | 8,76 → 2,70 | 8,76 → 2,70 |
| Dỗ ở nôi | 550 ms | 4,19 → 0,59 | 4,87 → 1,59 | 4,87 → 1,59 |

Cười ở nôi vượt 5°/khung với fade 150 ms dù đã dùng clip A5.M1. Fade riêng 650 ms đưa cửa sổ 550 ms xuống **2,53°/khung** trên nền Blender. Khi đo suốt tình huống, đỉnh cười Blender là 3,34°/khung ở khung 51. Khóc trong bồn và ở Nhà đạt trong 380 ms đầu trên Blender, rồi lần lượt lên 3,08 và 3,03°/khung trong 550 ms. Nền nôi Meshy có đỉnh 4,50°/khung sau cửa sổ chuyển trong lượt đo dài hơn.

### Chạm chân trên Blender

| Tình huống | Clip trước → sau | Tay 380 ms | Chân trái | Chân phải |
| --- | --- | --- | --- | --- |
| Nhà, trái | `react_kick_stand` → `react_kick_stand` | 4,76 → 4,77 | 10,41 → 14,28 | 10,41 → 14,28 |
| Nhà, phải | `react_kick_stand` → `react_kick_stand` | 4,76 → 4,77 | 10,41 → 14,28 | 10,41 → 14,28 |
| Ghế ăn, trái | `react_kick_seat` → `react_kick_L_seat` | 5,42 → 1,19 | 7,26 → 15,11 | 7,26 → 2,95 |
| Ghế ăn, phải | `react_kick_seat` → `react_kick_R_seat` | 5,42 → 1,08 | 7,26 → 2,97 | 7,26 → 15,14 |
| Bồn, trái | `react_kick_seat` → `react_kick_L_seat` | 1,20 → 1,21 | 7,26 → 15,12 | 7,26 → 2,97 |
| Bồn, phải | `react_kick_seat` → `react_kick_R_seat` | 1,17 → 1,17 | 7,26 → 2,97 | 7,26 → 15,13 |
| Bàn thay tã, trái | `react_kick` → `react_kick_L` | 1,14 → 1,14 | 7,24 → 17,14 | 7,19 → 3,34 |
| Bàn thay tã, phải | `react_kick` → `react_kick_R` | 1,19 → 1,19 | 7,24 → 3,39 | 7,19 → 17,12 |
| Nôi, trái | `react_kick` → `react_kick_L_sleep` | 1,12 → 1,12 | 7,22 → 17,11 | 7,21 → 3,32 |
| Nôi, phải | `react_kick` → `react_kick_R_sleep` | 1,18 → 1,18 | 7,22 → 3,37 | 7,21 → 17,06 |

Cột chân lấy đỉnh cả lượt trên đùi, cẳng chân và bàn chân. Ở nôi và bàn thay tã, chân được chạm có đỉnh khoảng 17°/khung, chân bên kia khoảng 3,3°/khung. Ghế ăn và bồn cho tỷ lệ tương tự. **Đá khi đứng còn vượt mục tiêu tay**, 4,77°/khung trong 380 ms đầu và 7,97°/khung ở gần cuối clip. Clip Blender đứng vẫn dùng chung cho hai chân. Với `meshy=all`, kick Meshy ở Nhà, ghế ăn và bàn thay tã tiếp tục dùng clip chung, còn nôi và bồn chọn theo bên từ Blender.

### Các clip Blender A5.M1 trong game

Harness đưa từng clip vào đúng tư thế tham chiếu. Với các clip có nhiều đường gọi, lượt này ép tên action để đo cả các clip ít xuất hiện. Bảng click ở trên kiểm riêng đường gọi thật. Đỉnh cả lượt gồm đoạn clip đang diễn và đoạn ra. Với idle, số liệu bắt đầu sau khung ép chọn clip của harness. Dấu — biểu thị clip chưa có ở mốc trước hoặc đã rời pool sau A5.M1. Đỉnh cả lượt có thể vượt 3°/khung do cử chỉ trong clip và trọng số runtime; phép kiểm asset ở trên áp riêng ngân sách theo giây.

<details>
<summary>Bảng 65 clip được dùng và lie_idle_d ở mốc cũ</summary>

| Clip | Tay 380 ms đầu | Tay cả lượt trước → sau |
| --- | --- | --- |
| `bassinet_idle` | — | 4,42 → 0,46 |
| `bassinet_idle_b` | — | 4,42 → 1,76 |
| `bassinet_idle_c` | — | 4,46 → 1,72 |
| `fall_asleep` | 6,00 → 1,74 | 6,00 → 4,79 |
| `grasp` | 4,97 → 4,97 | 5,81 → 5,81 |
| `highchair_idle` | — | 5,66 → 1,67 |
| `highchair_idle_b` | — | 5,66 → 1,80 |
| `highchair_idle_c` | — | 5,62 → 1,41 |
| `highchair_idle_d` | — | 5,59 → 1,14 |
| `idle_bounce` | — | 0,10 → 0,10 |
| `lie_idle` | — | 0,59 → 0,19 |
| `lie_idle_b` | — | 4,64 → 1,80 |
| `lie_idle_c` | — | 5,67 → 1,79 |
| `lie_idle_d` | — | 7,80 → — |
| `react_bottle` | 5,72 → 4,63 | 5,72 → 4,63 |
| `react_cry` | 2,57 → 2,85 | 5,52 → 6,00 |
| `react_cry_lie` | 6,12 → 4,49 | 6,12 → 7,63 |
| `react_cry_seat` | 5,91 → 1,51 | 5,91 → 2,39 |
| `react_cry_sleep` | — → 1,24 | — → 5,34 |
| `react_cry_tub` | 2,09 → 2,99 | 5,87 → 5,92 |
| `react_giggle` | 10,19 → 6,13 | 10,19 → 6,13 |
| `react_giggle_lie` | 12,79 → 7,91 | 12,79 → 7,91 |
| `react_giggle_seat` | 9,34 → 5,85 | 9,34 → 5,85 |
| `react_giggle_sleep` | — → 3,52 | — → 3,52 |
| `react_giggle_tub` | 5,54 → 5,59 | 7,74 → 5,85 |
| `react_kick` | 1,12 → 1,19 | 1,14 → 1,19 |
| `react_kick_L` | — → 1,15 | — → 1,15 |
| `react_kick_L_seat` | — → 1,11 | — → 1,11 |
| `react_kick_L_sleep` | — → 1,15 | — → 1,15 |
| `react_kick_R` | — → 1,12 | — → 1,12 |
| `react_kick_R_seat` | — → 1,15 | — → 1,15 |
| `react_kick_R_sleep` | — → 1,13 | — → 1,13 |
| `react_kick_seat` | 5,42 → 1,14 | 5,42 → 1,18 |
| `react_kick_sleep` | — → 1,20 | — → 1,20 |
| `react_kick_stand` | 4,76 → 4,77 | 7,30 → 7,97 |
| `react_laugh` | 11,24 → 8,28 | 11,44 → 8,46 |
| `react_laugh_lie` | 16,66 → 10,94 | 17,86 → 11,00 |
| `react_laugh_seat` | 10,79 → 8,19 | 10,79 → 8,19 |
| `react_laugh_sleep` | — → 1,65 | — → 3,34 |
| `react_laugh_tub` | 5,64 → 7,46 | 10,13 → 7,46 |
| `react_pet` | 0,49 → 0,50 | 0,49 → 0,50 |
| `react_pet_lie` | 0,54 → 0,51 | 0,59 → 0,51 |
| `react_pet_sleep` | — → 0,47 | — → 0,47 |
| `react_refuse` | 5,91 → 6,46 | 7,81 → 6,46 |
| `react_refuse_lie` | 5,58 → 6,15 | 11,19 → 6,15 |
| `react_refuse_seat` | 5,69 → 5,91 | 5,94 → 5,91 |
| `react_refuse_sleep` | — → 5,99 | — → 5,99 |
| `react_soothe` | 0,62 → 0,63 | 0,90 → 0,90 |
| `react_soothe_lie` | 0,57 → 0,53 | 0,82 → 0,88 |
| `react_soothe_sleep` | — → 0,56 | — → 1,10 |
| `react_wake` | 14,15 → 5,38 | 14,15 → 6,13 |
| `react_yawn` | 5,97 → 4,36 | 5,99 → 4,36 |
| `react_yawn_lie` | 7,93 → 3,88 | 10,15 → 4,08 |
| `react_yawn_sleep` | 7,30 → 2,74 | 7,30 → 2,87 |
| `sleep_idle` | — | 0,41 → 0,19 |
| `sleep_idle_b` | — | 1,34 → 1,34 |
| `sleep_idle_c` | — | 2,16 → 1,56 |
| `stand_idle` | — | 0,08 → 0,09 |
| `stand_idle_b` | — | 1,43 → 1,44 |
| `stand_idle_c` | — | 5,84 → 5,99 |
| `stand_idle_d` | — | 1,13 → 1,15 |
| `tub_idle` | — | 2,99 → 0,35 |
| `tub_idle_b` | — | 4,13 → 1,80 |
| `tub_idle_c` | — | 3,23 → 0,84 |
| `wake_up` | 10,75 → 3,46 | 10,75 → 5,95 |
| `wave_arms` | 5,92 → 5,91 | 5,98 → 5,96 |

</details>

## So skin và UV trong game

GLB giảm từ **1.692.496 B** xuống **1.682.384 B**, dưới ngân sách 1,7 MB. Trên 17.352 vertex, `POSITION` và `JOINTS_0` trùng nhau theo thứ tự vertex. Sai khác lớn nhất trên một thành phần trọng số là **0,00582** và tổng trọng số mỗi vertex vẫn bằng 1. UV lệch tối đa **0,00000763** mỗi trục, tương đương **0,016 texel** với ảnh 2.048 px.

Không thấy vết gãy da mới hoặc méo họa tiết UV ở vai, khuỷu, háng, cổ tay và đùi qua các cặp ảnh đã xem. Viền tay áo hơi bóp và tạo nếp ở vai khi giơ tay cao ở cả hai bản. Vị trí và dạng nếp tương tự giữa hai bản.

Mỗi contact sheet có năm cột theo thứ tự vai, khuỷu, háng, cổ tay, đùi. Hàng 1 và 2 là cặp trước/sau ở góc thứ nhất, hàng 3 và 4 là cặp trước/sau ở góc thứ hai. Camera cận khoảng 3×. Cả hai GLB dùng cùng animation tham chiếu từ `b76b15b` để cô lập thay đổi skin và UV, vẫn render trong game với cùng phòng và ánh sáng. Đã ẩn nội thất tĩnh ở cận cảnh để thấy bề mặt. 13 ảnh chọn lọc chiếm 2.018.216 B.

| Tư thế | Cận cảnh trước/sau |
| --- | --- |
| Đứng | [10 cặp góc](selected/skin-stand.jpg) |
| Ngồi | [10 cặp góc](selected/skin-seat.jpg) |
| Nằm | [10 cặp góc](selected/skin-lie.jpg) |
| Giơ tay | [10 cặp góc](selected/skin-raised.jpg) |

## Ảnh trong game

| Tình huống | Ảnh |
| --- | --- |
| Nôi | [Khóc](selected/bassinet-cry.jpg) · [Cười](selected/bassinet-laugh.jpg) · [Dỗ](selected/bassinet-soothe.jpg) |
| Chạm chân ở nôi | [Trái](selected/sleep-foot-L.jpg) · [Phải](selected/sleep-foot-R.jpg) |
| Chạm chân trên bàn thay tã | [Trái](selected/changing-foot-L.jpg) · [Phải](selected/changing-foot-R.jpg) |
| Giao diện nôi | [360×640](selected/viewport-360x640.png) · [Desktop 1920×1080](selected/viewport-1920x1080.png) |

Mỗi sheet tình huống có sáu góc camera của cùng khung. Các góc ngang có thể thấy thanh nôi che một phần bé. [Góc cao](selected/bassinet-laugh.jpg) ở ô cuối cho thấy trọn tư thế.

## Kiểm thử và tệp thay đổi

| Lệnh | Kết quả |
| --- | --- |
| `npm run build` | Qua. Vite vẫn cảnh báo chunk JS lớn hơn 500 kB sau minify. |
| `npm test` | 225/225 test trên 37 tệp. Test tốc độ góc mất 0,86 giây. |
| `npm run lint` | Qua ESLint và Prettier. |
| `npm run coverage` | 225/225 test trên 37 tệp. Core đạt 99,74% statements và lines, 97,97% branches, 100% functions. Test tốc độ góc mất 2,34 giây. |

- Runtime và config ở `src/config/clipSets.ts`, `src/config/idlePools.ts`, `src/config/reactionClips.ts`, `src/core/reactionClip.ts`, `src/game/baby/BabyController.ts` và `src/game/baby/TripoClips.ts`.
- Test ở `tests/assets/blenderMotion.test.ts`, `tests/assets/newbornRuntime.smoke.test.ts`, `tests/assets/tripoRuntime.test.ts` và `tests/core/reactionClip.test.ts`. Smoke test giải mã hai model được cấp 30 giây. Hai test hình học đã có timeout riêng được cấp 90 và 60 giây sau khi coverage chạy đồng thời với Chromium chạm timeout. Test tốc độ góc có giới hạn 20 giây.
- Harness ở `scripts/motion-fix-t5m2.mjs`. Báo cáo và ảnh ở `assets/previews/3d/motion-fix-T5M2/`.

Từ gốc working tree, đặt script cạnh runner Review 3 và trích GLB mốc cũ ra thư mục báo cáo tạm.

```sh
cp scripts/motion-fix-t5m2.mjs playwright-report/review3/t5m2.mjs
git show b76b15b:public/assets/3d/char_baby_boy_newborn_tripo_v1.glb > playwright-report/review3/t5m2-skin-reference.glb
node playwright-report/review3/run.mjs t5m2 false true all
```

Đo mốc trước trên worktree riêng ở `b76b15b`. Đặt cùng runner, `observer.js`, `extend.js`, `trace-secondary.js`, suite và GLB tham chiếu vào `playwright-report/review3/`, rồi chạy lệnh với `T5M2_BEFORE=1`. Hai lượt lưu trace và `metrics.json` theo chế độ. Lượt sau của báo cáo nằm trong `playwright-report/review3/t5m2-final/` và lượt trước nằm trong worktree tạm `/tmp/babylove-t5m2-before/playwright-report/review3/t5m2/`.

Đã chạy lại nguyên script T5.M1 trên Blender với bản T5.M2. Lượt này chạy xong chuỗi khóc, bình, vuốt, gaze, phản ứng ở nôi và ảnh viewport. Đo chuyển động và kiểm ảnh bằng Chrome headless với SwiftShader. Chưa đo hiệu năng trên thiết bị Android thật.
