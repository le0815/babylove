# T5.M1 — Sửa runtime hoạt ảnh

Nhánh `main`, mốc trước sửa `b296794`. DEV để thay đổi trong working tree, LEAD phụ trách commit.

## Kết quả

- Secondary dùng envelope 420 ms khi khóc và khi chuyển các nhịp cười, từ chối, ngáp và thở ngủ. Cánh tay, cẳng tay và ngón dùng chung trọng số. Clip khóc có track tay giữ quyền điều khiển tay.
- Bình lấy vị trí, forward và up từ mốc `mouth` trên đầu. Núm đi vào 8 mm và trục lệch tối đa 22° so với hướng vào mặt. Đổi toàn bộ ma trận của grip giữ đúng hướng bình dù rig có biến dạng xiên.
- Pet toàn thân giữ khung cuối tới khi vuốt kết thúc. Fade phản ứng toàn thân là 380 ms. Lớp bù `lie_idle` ở nôi có fade 550 ms và chỉ tác động lên vai, tay và ngón. Lớp bù tạm lấy khung đầu của idle ở nôi làm tham chiếu. Fade của vòng khóc Blender ngoài nôi là 750 ms.
- Gaze dùng hệ trục của ngực và hạn chế cộng góc cùng trục với pet/recoil. Hệ số đuổi theo ngón thay đổi khi đổi dấu.

## Kiểm thử tự động

- `npm run build` và `npm run lint` qua. Vite báo bundle JS lớn hơn 500 kB sau minify.
- `npm test` qua 218/218 test trên 36 tệp.
- `npm run coverage -- --maxWorkers=1` qua 218/218 test. Coverage core đạt 100% statements, functions và lines, 98,2% branches. Lượt nhiều worker chạm timeout ở hai test render asset, nên chạy lại một worker.

## Đo khóc ở bước cố định 60 Hz

Mỗi ô ghi trước → sau, đơn vị °/khung, lấy góc quaternion cục bộ lớn nhất trên vai, cánh tay, cẳng tay và bàn tay. Hai lượt A/B dùng cùng clip idle và khởi động lại pha trước tình huống. A/B tắt toàn bộ phần `applyGaze` và giữ mixer chạy. Soothe chen ngang sau 35 khung, lượt hết khóc dùng cửa sổ state 1.100 ms. Phòng đổi qua điều hướng thật.

| Chế độ | Phòng | Khung vào | Đỉnh 380 ms đầu | Khung hết | Khung soothe | Đỉnh 100 ms sau soothe |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `false` | Ghế ăn | 26.62 → 0.31 | 26.62 → 5.91 | 25.52 → 0.24 | 22.72 → 0.80 | 22.72 → 1.30 |
| `false` | Bồn | 24.21 → 0.25 | 24.21 → 2.09 | 23.59 → 3.05 | 26.30 → 1.92 | 26.30 → 3.40 |
| `false` | Nhà | 26.71 → 0.35 | 26.71 → 2.57 | 24.91 → 0.08 | 23.60 → 0.88 | 23.60 → 1.40 |
| `true` | Ghế ăn | 26.62 → 0.31 | 26.62 → 5.91 | 25.52 → 0.24 | 22.72 → 0.80 | 22.72 → 1.30 |
| `true` | Bồn | 26.22 → 0.25 | 26.22 → 2.09 | 21.65 → 3.05 | 26.65 → 1.92 | 26.65 → 3.40 |
| `true` | Nhà | 22.33 → 0.35 | 22.33 → 2.57 | 26.03 → 0.08 | 25.74 → 0.88 | 25.74 → 1.40 |
| `all` | Ghế ăn | 26.88 → 0.82 | 26.88 → 3.20 | 25.54 → 0.17 | 22.38 → 0.18 | 22.38 → 1.35 |
| `all` | Bồn | 26.79 → 1.31 | 26.79 → 4.31 | 23.15 → 0.58 | 25.07 → 0.30 | 25.07 → 2.46 |
| `all` | Nhà | 25.53 → 1.04 | 25.53 → 5.70 | 22.32 → 1.98 | 25.90 → 4.48 | 25.90 → 5.06 |

| Chế độ | Phòng rời đi | 100 ms trước cắt | Khung cắt | 100 ms sau cắt | Opacity khi cắt trước → sau |
| --- | --- | ---: | ---: | ---: | ---: |
| `false` | Ghế ăn | 2.23 → 1.88 | 98.07 → 60.29 | 0.49 → 0.49 | 0.00 → 0.00 |
| `false` | Bồn | 4.80 → 3.76 | 86.43 → 51.56 | 0.49 → 0.49 | 0.00 → 0.00 |
| `false` | Nhà | 1.74 → 2.53 | 91.18 → 45.62 | 0.09 → 0.09 | 0.00 → 0.00 |
| `true` | Ghế ăn | 2.01 → 1.81 | 95.29 → 63.01 | 0.49 → 0.49 | 0.00 → 0.00 |
| `true` | Bồn | 4.79 → 3.76 | 86.41 → 52.75 | 0.49 → 0.49 | 0.00 → 0.00 |
| `true` | Nhà | 1.63 → 2.34 | 94.87 → 45.75 | 0.09 → 0.09 | 0.00 → 0.00 |
| `all` | Ghế ăn | 1.25 → 0.18 | 84.31 → 81.93 | 1.47 → 1.47 | 0.00 → 0.06 |
| `all` | Bồn | 1.24 → 0.30 | 89.25 → 88.78 | 1.47 → 1.47 | 0.00 → 0.00 |
| `all` | Nhà | 5.58 → 5.76 | 37.69 → 46.39 | 0.32 → 0.32 | 0.00 → 0.00 |

Bước đầu của trạng thái khóc giảm từ tối đa **26.88°** xuống **1.31°**. Khi tắt secondary, mixer vẫn có đỉnh **5.91°/khung** trong 380 ms đầu ở các clip hiện tại. Điều hướng đổi tư thế khi canvas ở đáy fade. Harness lấy mẫu đầu tiên ở độ mờ 0–0,06 rồi đo lại các khung kế tiếp. Một số cửa sổ còn vượt 3° do chuyển động từ mixer trong cả lượt bật và tắt secondary.

## Bình sữa

Góc giữa trục đáy → núm và hướng vào mặt, đo từ lúc bắt đầu giữ núm. Tất cả mẫu đặt núm sâu 8 mm tính từ mốc `mouth`.

| `meshy` | Clip giữ bình | 317 ms | 917 ms |
| --- | --- | ---: | ---: |
| `false` | `react_bottle` | 15.68 → 13.20 | 11.92 → 18.55 |
| `true` | `react_bottle` | 17.94 → 13.20 | 10.95 → 18.55 |
| `all` | `meshy_bottle_highchair` | 117.64 → 13.20 | 98.13 → 18.55 |

## Vuốt 5 giây

Đo trọng số action ở 60 khung cuối còn ghi nhận vuốt. Mô phỏng bằng thao tác kéo chuột và giữ liên tục trong 300 khung.

| `meshy` | Clip | Số khung có trọng số 0 | Trọng số cuối |
| --- | --- | ---: | ---: |
| `false` | `react_pet` | 0 → 0 | 1.00 → 1.00 |
| `true` | `react_pet` | 0 → 0 | 1.00 → 1.00 |
| `all` | `meshy_pet_stand` | 60 → 0 | 0.00 → 1.00 |

## Chuyển clip ở nôi

Đỉnh ở 33 khung đầu (550 ms), đơn vị °/khung. Cột thân gồm hông, cột sống, ngực và đầu. Đỉnh tay của soothe tăng từ 1,59° lên 4,87° khi thêm lớp bù tay cho idle Meshy. Khóc và cười giảm đỉnh tay ở cả ba chế độ.

| `meshy` | Phản ứng | Tay | Thân |
| --- | --- | ---: | ---: |
| `false` | `cry` | 26.66 → 9.25 | 2.06 → 0.69 |
| `false` | `soothe` | 15.32 → 4.19 | 0.59 → 0.90 |
| `false` | `laugh` | 22.73 → 9.91 | 1.11 → 0.83 |
| `true` | `cry` | 26.01 → 8.26 | 1.48 → 0.68 |
| `true` | `soothe` | 1.59 → 4.87 | 0.22 → 0.22 |
| `true` | `laugh` | 16.66 → 8.76 | 2.34 → 0.65 |
| `all` | `cry` | 24.08 → 8.26 | 0.74 → 0.73 |
| `all` | `soothe` | 1.59 → 4.87 | 0.22 → 0.22 |
| `all` | `laugh` | 16.66 → 8.76 | 2.72 → 0.68 |

## Gaze đảo hướng

Mức tăng sai lệch tối đa do lớp gaze sau mixer, đo trong sáu khung đầu sau khi đổi từ trái sang phải và từ trên xuống dưới. So góc giữa hướng đầu và vector tới ngón trước/sau `applyGaze` trên cùng khung. Đơn vị là độ, 0 nghĩa là lớp gaze không làm tăng sai lệch trong cửa sổ đo.

| `meshy` | Phòng | Đảo ngang | Đảo dọc |
| --- | --- | ---: | ---: |
| `false` | Nhà | 8.29 → 0.86 | 7.24 → 2.55 |
| `false` | Ghế ăn | 10.00 → 2.61 | 7.19 → 2.47 |
| `false` | Bồn | 9.40 → 1.99 | 4.69 → 0.00 |
| `false` | Bàn thay tã | 7.48 → 0.08 | 4.96 → 0.28 |
| `false` | Nôi | 9.13 → 1.69 | 7.40 → 2.79 |
| `true` | Nhà | 8.29 → 0.86 | 7.24 → 2.55 |
| `true` | Ghế ăn | 10.00 → 2.61 | 7.19 → 2.47 |
| `true` | Bồn | 9.40 → 1.99 | 4.69 → 0.00 |
| `true` | Bàn thay tã | 7.48 → 0.08 | 4.96 → 0.28 |
| `true` | Nôi | 10.50 → 1.03 | 8.84 → 1.91 |
| `all` | Nhà | 8.45 → 1.13 | 7.41 → 2.58 |
| `all` | Ghế ăn | 10.36 → 2.89 | 6.77 → 2.10 |
| `all` | Bồn | 7.62 → 1.15 | 4.70 → 0.12 |
| `all` | Bàn thay tã | 10.02 → 0.00 | 6.40 → 1.76 |
| `all` | Nôi | 10.50 → 1.03 | 8.84 → 1.91 |

## Ảnh chọn lọc

Mỗi sheet có sáu góc cùng tư thế, gồm chính diện, hai góc 3/4, hai góc bên và góc trên. Các ảnh orbit cắt một phần vật cản của phòng bằng mặt phẳng.

| `meshy` | Bình 317 ms | Bình 917 ms | Khóc ghế ăn | Khóc bồn | Khóc Nhà |
| --- | --- | --- | --- | --- | --- |
| `false` | [6 góc](selected/false-bottle-317.jpg) | [6 góc](selected/false-bottle-917.jpg) | [6 góc](selected/false-cry-kitchen.jpg) | [6 góc](selected/false-cry-bathroom.jpg) | [6 góc](selected/false-cry-home.jpg) |
| `true` | [6 góc](selected/true-bottle-317.jpg) | [6 góc](selected/true-bottle-917.jpg) | [6 góc](selected/true-cry-kitchen.jpg) | [6 góc](selected/true-cry-bathroom.jpg) | [6 góc](selected/true-cry-home.jpg) |
| `all` | [6 góc](selected/all-bottle-317.jpg) | [6 góc](selected/all-bottle-917.jpg) | [6 góc](selected/all-cry-kitchen.jpg) | [6 góc](selected/all-cry-bathroom.jpg) | [6 góc](selected/all-cry-home.jpg) |

| `meshy` | 360×640 | 390×844 | Desktop 1920×1080 |
| --- | --- | --- | --- |
| `false` | [Ảnh](selected/false-360x640.png) | [Ảnh](selected/false-390x844.png) | [Ảnh](selected/false-1920x1080.png) |
| `true` | [Ảnh](selected/true-360x640.png) | [Ảnh](selected/true-390x844.png) | [Ảnh](selected/true-1920x1080.png) |
| `all` | [Ảnh](selected/all-360x640.png) | [Ảnh](selected/all-390x844.png) | [Ảnh](selected/all-1920x1080.png) |

![Bình sữa Meshy ở 317 ms, sáu góc](selected/all-bottle-317.jpg)

![Khóc ở ghế ăn Blender, sáu góc](selected/false-cry-kitchen.jpg)

## Tệp đã sửa

- `src/config/character.ts`, `src/config/clipSets.ts`, `src/config/itemTray.ts`
- `src/core/bottlePose.ts`, `src/core/lookAt.ts`, `src/core/secondaryMotion.ts`
- `src/game/CareProps.ts`, `src/game/baby/BabyController.ts`, `src/game/baby/TripoClips.ts`, `src/game/roomScene.ts`
- `tests/assets/tripoRuntime.test.ts`, `tests/core/bottlePose.test.ts`, `tests/core/lookAt.test.ts`, `tests/core/secondaryMotion.test.ts`
- `scripts/motion-fix-t5m1.mjs`

## Lặp lại và giới hạn

Từ gốc repo, sao chép `scripts/motion-fix-t5m1.mjs` vào cạnh `playwright-report/review3/run.mjs`, rồi chạy:

```sh
cp scripts/motion-fix-t5m1.mjs playwright-report/review3/t5m1.mjs
node playwright-report/review3/run.mjs t5m1
```

Trace trước và sau nằm trong `playwright-report/review3/t5m1-before-verified/` và `playwright-report/review3/t5m1-after-verified/`. Lượt đo bình sau khi sửa ma trận grip nằm trong t5m1-bottle-final/. Lượt gaze riêng dùng các thư mục `t5m1-gaze-before/` và `t5m1-gaze-after/` cùng harness. `metrics.json` đính kèm số đo và hai nhánh A/B. SHA-256 của 9 GLB trong `public/assets/3d/` khớp giữa hai lượt.

Báo cáo và ảnh nằm trong `playwright-report/motion-fix-T5M1/` để DEV giữ phạm vi tệp trong lúc ART làm việc. Bản ZIP dùng đường dẫn `assets/previews/3d/motion-fix-T5M1/` cho LEAD. Shader chạy bằng Chrome headless/SwiftShader. Chưa đo FPS trên Android thật vì máy chạy harness thiếu ADB và thiết bị Android. Lỗi dữ liệu clip và việc thay đổi sanitizer thuộc T5.M2.
