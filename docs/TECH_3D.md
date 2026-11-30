# Baby Love 3D — Thiết kế kỹ thuật

> Trạng thái: **BẢN NHÁP (2026-11-30), chờ duyệt** cùng GDD v2.0. Người sở hữu: LEAD.
> Phạm vi: cách chuyển phần hiển thị từ Phaser 2D sang 3D trên web mà **giữ nguyên logic lõi** (`src/core/`, `src/config/`). Gameplay: [GDD.md](../GDD.md). Mỹ thuật: [ART_3D.md](ART_3D.md).

## 1. Mục tiêu và ràng buộc
| Mục tiêu | Chỉ tiêu |
|---|---|
| Chạy trong trình duyệt, không cài đặt | Chrome/Edge/Samsung Internet Android 10+, Safari iOS 16+, Chrome/Firefox/Safari desktop |
| Mượt trên điện thoại tầm trung | 60 fps mục tiêu; sàn 30 fps trên máy yếu (vd Android 4 GB RAM, GPU Mali-G52) |
| Tải nhanh | lần đầu ≤ 8 MB (nén), vào được Phòng ngủ ≤ 5 giây trên 4G; các phòng khác tải nền |
| Bộ nhớ | ≤ 250 MB heap + GPU trên mobile |
| Giữ logic | `src/core/**` không đổi API; độ phủ test ≥ 90% giữ nguyên |
| Build tĩnh | `vite build` ra thư mục tĩnh, host được trên bất kỳ static hosting nào |

## 2. Chọn engine
| Tiêu chí | three.js | Babylon.js | PlayCanvas (engine) |
|---|---|---|---|
| Kích thước lõi | nhỏ (~170 kB min+gz phần dùng tới, tree-shake được) | lớn (~1 MB+ nếu không chọn lọc module) | trung bình |
| glTF + skin + morph | có (`GLTFLoader`, `AnimationMixer`, morph qua texture từ r133) | có, đầy đủ sẵn | có |
| Meshopt / KTX2 | có (`MeshoptDecoder`, `KTX2Loader`) | có | có |
| Tích hợp Vite + TS | tự nhiên, import ES module | được | được, thường kèm editor |
| Đường lên WebGPU | `WebGPURenderer` có fallback WebGL 2 | có | có |
| Rủi ro | phải tự viết khung (scene manager, input) | thừa tính năng, bundle nặng | thiên về editor đóng |

**Đề xuất: three.js** (bản ổn định mới nhất, khoá phiên bản trong `package.json`).
- Lý do: game có một nhân vật và vài phòng nhỏ, không cần vật lý hay editor; cần bundle nhỏ cho mobile; đội đã quen Vite + TS thuần.
- Renderer: **`WebGLRenderer` (WebGL 2)** cho bản phát hành đầu — ổn định nhất trên Safari/Android cũ. `WebGPURenderer` để sau, chỉ bật khi đã test đủ thiết bị; không dùng tính năng chỉ có ở WebGPU (compute).
- Không dùng React/R3F: UI ít, HTML/CSS thuần + TS đủ; tránh thêm runtime.

## 3. Kiến trúc
```
┌──────────────────────────────── index.html ────────────────────────────────┐
│  #stage (9:16, giữa màn hình)                                              │
│   ├─ <canvas>  ← three.js Renderer (cảnh 3D phòng + bé + đồ vật)           │
│   └─ #ui       ← HTML/CSS: HUD, khay, cửa hàng, hộp thoại, toast           │
└────────────────────────────────────────────────────────────────────────────┘
        ▲ render state                     │ input (pointer events)
        │                                  ▼
┌─────────────── src/game/ (mới) ───────────────┐      ┌──── src/core/ (giữ) ────┐
│ GameLoop  — rAF, tick cố định 1 s cho core,   │─────▶│ babyState.tick/derive   │
│             delta cho hoạt ảnh                │      │ care.useItem            │
│ RoomManager — tải/giải phóng cảnh phòng       │◀─────│ progression, inventory  │
│ BabyController — máy trạng thái hoạt ảnh,     │      │ save/autosave, records  │
│             morph mặt, look-at, IK tay        │      └─────────────────────────┘
│ InputRouter — raycast, cử chỉ (tap/swipe/     │      ┌──── src/config/ (giữ+) ─┐
│             hold/drag), phân phối tới đích    │─────▶│ stats, items, layout→   │
│ Interactions — Feed, Bath, Diaper, Sleep,     │      │ ui, render (mới)        │
│             Toy, Medicine (mỗi cái 1 module)  │      └─────────────────────────┘
│ Fx — hạt (bọt, nước, Zzz, nước mắt, pháo giấy)│
│ AssetLoader — manifest, GLTF/KTX2/Meshopt     │
└───────────────────────────────────────────────┘
```

### 3.1 Nguyên tắc
- **`src/core/` không import three.js hay DOM** (giữ quy tắc cũ). Mọi quyết định gameplay (có ăn được không, cộng bao nhiêu) vẫn do core trả về; tầng 3D chỉ diễn.
- Tầng 3D phát **sự kiện ý định** (`feed(item)`, `bathRinsed(coverage)`, `toggleLight()`), gọi core, nhận kết quả (`refused`, `ok`, `levelUps`…) rồi chọn hoạt ảnh.
- Logic thuần mới (máy trạng thái hoạt ảnh, phân loại cử chỉ, tính độ phủ bọt) đặt ở `src/core/` hoặc `src/game/logic/` **không phụ thuộc three.js** để unit test được.
- Mọi con số hiển thị (thời lượng cross-fade, ngưỡng vuốt, số cục bọt tối đa, FOV) đặt trong `src/config/render.ts` / `src/config/ui.ts`.

### 3.2 Cấu trúc thư mục đề xuất
```
src/
  main.ts                # khởi tạo Renderer, UI, GameLoop
  config/                # giữ; thêm render.ts (camera, ánh sáng, chất lượng), ui.ts (thay layout.ts)
  core/                  # giữ nguyên + thêm gesture.ts, bathCoverage.ts, animState.ts (thuần)
  game/
    GameLoop.ts
    RoomManager.ts
    rooms/               # Bedroom.ts, Kitchen.ts, Bathroom.ts, Playroom.ts, Medicine.ts
    baby/                # BabyController.ts, FaceMorphs.ts, LookAt.ts, HitZones.ts
    interactions/        # Feed.ts, Bath.ts, Diaper.ts, Sleep.ts, Toy.ts, Medicine.ts
    fx/                  # Particles.ts, Foam.ts, Water.ts
    assets/              # AssetLoader.ts, manifest types
    quality.ts           # chọn mức chất lượng, dynamic resolution
  ui/                    # HTML/CSS components: Hud.ts, NavBar.ts, Tray.ts, Shop.ts, Dialog.ts, Toast.ts
  i18n/vi.ts             # giữ
public/assets/3d/        # .glb, .ktx2 đã tối ưu (sinh từ assets/3d/)
assets/3d/               # nguồn: .blend, texture gốc (Git LFS nếu > 10 MB)
```
`src/scenes/` (Phaser) bị xoá ở cuối M3D-1, cùng dependency `phaser`.

## 4. Render
- **Renderer:** `WebGLRenderer({ antialias: false, powerPreference: 'high-performance', alpha: false })`; khử răng cưa bằng render ở DPR cao (≤ 2) thay vì MSAA trên máy yếu; MSAA 4× chỉ ở mức chất lượng Cao.
- **Màu:** `outputColorSpace = SRGBColorSpace`, tone mapping `ACESFilmic` hoặc `AgX` nhẹ (exposure 1.0) — chốt khi duyệt art.
- **Shading:** `MeshToonMaterial` với `gradientMap` 3–4 dải (texture 4×1, `NearestFilter`) cho bé và đồ vật; phòng dùng `MeshLambertMaterial`/`MeshBasicMaterial` + **ánh sáng nướng sẵn (lightmap/vertex color)** để rẻ. Rim light bằng `onBeforeCompile` thêm fresnel, hoặc chuyển sang TSL khi lên `WebGPURenderer`.
- **Viền (tuỳ chọn):** inverted hull (mesh nhân bản phồng theo normal, `side: BackSide`, màu đậm cùng tông) chỉ cho bé; không dùng post-process outline (tốn trên mobile).
- **Ánh sáng động:** 1 `HemisphereLight` + 1 `DirectionalLight`; **không đổ bóng thời gian thực** — bóng bé là một **blob shadow** (quad có texture tròn mờ) dưới bé. Đổi ngày/đêm = nội suy màu/cường độ đèn + đổi lightmap phòng.
- **Hậu kỳ:** không có ở bản đầu (bloom/DOF tốn fill-rate).

### 4.1 Mức chất lượng và độ phân giải động
| Mức | Điều kiện chọn ban đầu | DPR tối đa | MSAA | Hạt tối đa | Viền bé |
|---|---|---|---|---|---|
| Cao | desktop, hoặc mobile GPU mạnh | 2 | 4× | 400 | có |
| Vừa | mặc định mobile | 1.5 | không | 200 | có |
| Thấp | `deviceMemory ≤ 3`, hoặc đo fps < 40 | 1 | không | 80 | không |

- Đo fps trung bình 2 giây; < 50 fps liên tục 4 giây → giảm DPR 0.25 (không dưới 1); > 58 fps 10 giây → tăng lại tới trần của mức.
- Tab ẩn (`visibilitychange`) → dừng render loop, core vẫn tính bù khi quay lại như hiện tại.
- Mất WebGL context (`webglcontextlost`) → hiện "Đang tải lại…", tạo lại renderer và nạp lại tài nguyên từ cache.

### 4.2 Ngân sách hiệu năng (mỗi khung hình)
| Hạng mục | Ngân sách |
|---|---|
| Draw call | ≤ 60 (mục tiêu), trần 100 |
| Tam giác | ≤ 80k toàn cảnh (bé ≤ 12k, phòng ≤ 40k, đồ vật đang hiện ≤ 15k) |
| Skinned mesh | 1 (bé) + tay người lớn khi cần |
| Morph target hoạt động cùng lúc | ≤ 8 |
| Texture GPU | ≤ 48 MB |
| JS mỗi khung | ≤ 4 ms trên máy tầm trung |

Nguồn tham khảo ngân sách: PlayCanvas khuyến nghị 100–200 draw call cho mobile yếu; Android Developers khuyên giảm tam giác nhỏ li ti và giữ chỉ số đỉnh trong giới hạn 16-bit index (≤ 65 535 đỉnh/mesh). Ngân sách trên đặt chặt hơn để có dư cho thiết bị yếu.

## 5. Camera và bố cục
- Khung `#stage` giữ tỉ lệ **9:16**, cao tối đa bằng cửa sổ; thừa hai bên tô nền CSS (giữ quy tắc cũ, bỏ phóng bội số nguyên).
- Mỗi phòng có camera định nghĩa trong file `.glb` của phòng (camera tên `cam_main`, FOV, vị trí) → art chỉnh bố cục mà không sửa code. `anchor_baby`, `anchor_tray`, `anchor_shower`, `anchor_lamp` là các empty trong phòng.
- Vùng an toàn: HUD trên chiếm 0–13% chiều cao, khay + nav dưới chiếm 78–100%. Bé phải nằm trong 20–78%.
- Màn hình rất dài (> 9:19.5): giữ 9:16 cho cảnh, kéo dài nền CSS; không kéo giãn camera.

## 6. Nhập liệu (InputRouter)
1. Lắng nghe `pointerdown/move/up/cancel` trên `#stage` (`touch-action: none`). UI HTML nhận sự kiện trước; chỉ khi không trúng UI mới tới 3D.
2. Phân loại cử chỉ (thuần, `src/core/gesture.ts`, có test):
   - `tap`: thả trong < 300 ms, di chuyển < 12 px.
   - `hold`: giữ ≥ 2000 ms, di chuyển < 12 px (phát `holdProgress` liên tục để UI vẽ vòng tiến độ).
   - `swipe`: di chuyển ≥ 60 px trong < 500 ms (đổi phòng nếu bắt đầu ở vùng trống).
   - `stroke`: di chuyển liên tục ≥ 120 px với vận tốc < 1,5 px/ms trên bé (vuốt ve) hoặc khi đang cầm công cụ (chà bọt, khăn ướt).
   - `drag`: bắt đầu trên vật phẩm/khay.
   - `spam`: > 6 tap trong 3 s (giữ `LAYOUT.spamCount` cũ, chuyển sang `config/ui.ts`).
3. Raycast `Raycaster` vào **hit-zone** của bé: các collider đơn giản (cầu/capsule vô hình) gắn vào xương `head`, `cheek_L/R`, `chest`, `belly`, `hand_L/R`, `foot_L/R`. Không raycast lên skinned mesh thật (đắt và sai khi skin biến dạng).
4. Đồ vật tương tác (đèn, vòi sen, tủ lạnh, đồ chơi) có collider riêng, tên tiền tố `hit_`.
5. `classifyTouch` hiện có được mở rộng nhận `zone` thay vì `localY`.

## 7. Hoạt ảnh bé (BabyController)
- Một `AnimationMixer` cho bé; mỗi clip là một `AnimationAction`. Chuyển trạng thái bằng `crossFadeTo` 150 ms (phản ứng) / 300 ms (idle ↔ nhu cầu).
- **Hai lớp:**
  1. Thân: một clip tại một thời điểm theo máy trạng thái ưu tiên (GDD §8.1): `reaction > care > need > idleAction > idle`.
  2. Mặt: morph target được điều khiển **bằng code** (không nằm trong clip thân), cộng dồn: biểu cảm nền theo Tâm trạng + chớp mắt ngẫu nhiên 2–6 s + biểu cảm phản ứng. Clip có thể kèm track morph riêng cho khoảnh khắc đặc biệt (khóc), khi đó lớp code nhường quyền.
- **Thở:** clip `idle` lặp; khi ngủ đổi sang biên độ chậm hơn.
- **Look-at:** xoay xương `neck` (30%) và `head` (70%) về điểm chạm, giới hạn góc theo GDD §8.1, nội suy bằng slerp; mắt dùng morph `look_L/R/U/D` hoặc xoay xương mắt.
- **IK tay (nắm ngón tay):** IK 2 khớp đơn giản cho `upperarm → forearm → hand`, mục tiêu là điểm chạm trên mặt phẳng trước bé; P1.
- **Squash & stretch:** scale xương `head` ±6% trong 120 ms khi bị chạm; má dùng morph `cheek_squish_L/R`.
- Máy trạng thái là **hàm thuần** `nextAnim(state, event) → {clip, fade, face}` trong `src/core/animState.ts` để test được.

## 8. Các tương tác chính (ánh xạ GDD §8)
| Tương tác | Module | Kỹ thuật |
|---|---|---|
| Cho ăn | `Feed.ts` | khay = 3 slot neo vào `anchor_tray`; món bay theo Bézier bậc 2 tới xương `mouth` trong 0,4 s; gọi `useItem`; kết quả `refused` → bay về |
| Tắm | `Bath.ts` + `Foam.ts` | bông tắm theo ngón tay chiếu lên mặt phẳng trước bé; mỗi 60 ms khi chà trúng hit-zone → sinh 1 cục bọt (sprite/instanced mesh) gắn vào xương của zone, tối đa 40; `bathCoverage.ts` tính tỉ lệ 8 vùng có bọt; vòi sen giữ → `Water.ts` (hạt rơi, instanced) và xoá bọt trong bán kính dưới vòi; kết thúc gọi core với `coverage` |
| Khăn ướt | `Bath.ts` | texture bẩn là lớp mask; chà làm giảm `dirtAmount` uniform theo zone |
| Thay bỉm | `Diaper.ts` | đổi camera sang `cam_changing` trong phòng tắm; chuỗi bước có hướng dẫn; mesh bỉm cũ/mới bật tắt |
| Ngủ | `Sleep.ts` | tween ánh sáng 1 s, đổi lightmap đêm, bật hạt "Zzz"; logic thức theo GDD §8.4 đặt trong core |
| Đồ chơi/thuốc | `Toy.ts`, `Medicine.ts` | mô hình bay tới bé + clip tương ứng |

## 9. Tài nguyên 3D (pipeline)
```
Blender (.blend, assets/3d/src)
  └─ Export glTF 2.0 (.glb): +Y up, mét, áp dụng transform, skin + morph (normals), clip NLA
      └─ gltf-transform (script npm run assets:3d)
           ├─ dedup, prune, weld, resample (hoạt ảnh)
           ├─ meshopt  (nén hình học + morph + hoạt ảnh — KHÔNG dùng Draco vì không hỗ trợ morph)
           ├─ ktx2: ETC1S cho texture màu, UASTC cho normal map (nếu có)
           └─ ra public/assets/3d/*.glb
```
- Loader: `GLTFLoader` + `MeshoptDecoder` + `KTX2Loader` (transcoder Basis để trong `public/basis/`, đúng phiên bản three.js).
- `assets/manifest.json` mở rộng (schema v2): `{ "key", "file", "type": "glb|ktx2|audio", "room"?, "preload": true|false }`. Code chỉ tải qua manifest (giữ quy tắc).
- Tải theo nhóm: `boot` (bé hiện tại + Phòng ngủ + UI) → vào game; các phòng khác tải nền khi rảnh (`requestIdleCallback`), có cache Service Worker (tuỳ chọn, M3).
- Thumbnail cửa hàng: render mỗi vật phẩm một lần vào `OffscreenCanvas`/render target 128×128 lúc tải, lưu `ImageBitmap`; không render 3D trực tiếp trong lưới cửa hàng.

## 10. UI (HTML/CSS)
- Mỗi thành phần UI là một lớp TS nhỏ tạo DOM, nhận state, không framework. Chuỗi qua `t('key')`.
- Font: font tròn dễ đọc có hỗ trợ tiếng Việt (đề xuất *Baloo 2* hoặc *Quicksand*, OFL), tự host.
- Kích thước theo `cqw/cqh` của `#stage` (container queries) để UI co theo khung 9:16.
- Chạm tối thiểu 44×44 CSS px.
- Màu lấy từ `assets/palette.hex` → CSS custom properties.

## 11. Kiểm thử
| Lớp | Công cụ | Nội dung |
|---|---|---|
| Logic | Vitest | core hiện có + `gesture`, `animState`, `bathCoverage`, logic ngủ/thức; độ phủ ≥ 90% |
| Tài nguyên | Vitest | manifest v2 hợp lệ; mọi `.glb` có đủ xương, morph, clip, empty bắt buộc (đọc bằng `@gltf-transform/core` trong Node) |
| Smoke | Playwright | Chrome có WebGL (SwiftShader trên CI): vào game, đổi phòng, cho ăn, tắm, ngủ; chụp ảnh 360×640, 390×844, 1920×1080; đọc trạng thái qua `window.__babylove` (chỉ build dev) thay vì so pixel |
| Hiệu năng | thủ công + script | `renderer.info` (draw call, tam giác) hiển thị ở overlay dev (`?debug=1`); đo trên điện thoại thật qua `chrome://inspect` (adb) |
| Thiết bị | thủ công | ít nhất: Android tầm trung (vd Samsung A-series), Android yếu 3–4 GB RAM, iPhone (Safari) |

## 12. Kế hoạch chuyển đổi
1. **M3D-0 (spike, ~1 tuần):** thêm `three` vào dependency, `src/game/` tối thiểu song song với Phaser sau cờ `?renderer=3d`. Bé blockout + Phòng ngủ blockout, tap đầu/bụng, đèn ngủ. Đo fps + kích thước bundle trên điện thoại thật. Kết quả: ảnh + link cho chủ dự án duyệt phong cách và hiệu năng.
2. **M3D-1:** làm từng phòng (Ngủ → Bếp → Tắm), HUD HTML, cửa hàng, màn chào/tạo bé/thua. Mỗi tính năng xong thì smoke test 3D tương ứng thay smoke Phaser.
3. **Cắt Phaser:** khi 3D đạt toàn bộ phạm vi M1 → xoá `src/scenes/`, `phaser`, asset 2D khỏi `public/` (nguồn 2D giữ trong `assets/legacy-2d/` để tham khảo).
4. Save không đổi (GDD §14) → người chơi bản 2D vào bản 3D bình thường.

## 13. Rủi ro
| Rủi ro | Ảnh hưởng | Giảm thiểu |
|---|---|---|
| Sản xuất mô hình + hoạt ảnh 3D chậm hơn pixel art | trễ M3D-1 | blockout sớm; dùng chung bộ xương 3 giai đoạn; ưu tiên P0; morph mặt thay cho nhiều clip |
| Hiệu năng trên Android yếu | giật, nóng máy | ngân sách §4.2, mức chất lượng, không bóng thời gian thực, đo trên máy thật mỗi mốc |
| Morph target lỗi trên một số GPU mobile | mặt không đổi biểu cảm | test sớm ở M3D-0; dự phòng thay biểu cảm bằng texture mắt/miệng (UV offset) |
| Safari iOS mất WebGL context khi chuyển app | màn đen | xử lý `webglcontextlost` (§4.1) |
| Bundle phình (three + loader + basis) | tải chậm | import theo module, tách chunk loader, nén Brotli khi host |
| Tương thích save | mất tiến độ | không đổi cấu trúc save; test load save v1 trong CI |

## 14. Môi trường làm việc (kiểm tra 2026-11-30)
| Hạng mục | Trạng thái | Ghi chú |
|---|---|---|
| Blender | ✅ 5.3 (flatpak `org.blender.Blender`, quyền đọc ghi toàn máy) | chạy không giao diện đã thử: dựng mesh + shape key + xương, xuất `.glb`, render EEVEE ra PNG. Lệnh: ART_3D §13.1 |
| Node / npm | ✅ Node 26.13, npm 12.2 | chỉ chạy trong clone `~/dev/babylove`, không chạy trên `~/cloudfly` |
| Clone DEV `~/dev/babylove` | ⚠️ đang ở nhánh `chore/scaffold`, chậm `origin/main` 47 commit | trước T3.0: `git fetch` rồi tạo nhánh task từ `origin/main` |
| `three`, `@gltf-transform/cli` | ⏳ chưa cài | thêm vào `package.json` trong T3.0 (ghim phiên bản) |
| Chrome cho Playwright | ✅ `/usr/bin/google-chrome` | chưa có trình duyệt riêng của Playwright (`~/.cache/ms-playwright`); dùng `channel: 'chrome'` hoặc `npx playwright install chromium` ở T3.11 |
| ffmpeg | ✅ | ghép ảnh duyệt, quay vòng turntable → mp4/gif. Không có ImageMagick (không bắt buộc) |
| Điện thoại Android (adb) | ⚠️ hiện không có thiết bị nào kết nối | cắm lại trước T3.2 để đo fps qua `chrome://inspect` |

## 15. Nguồn tham khảo
- So sánh three.js / Babylon.js / PlayCanvas 2026 (Utsubo): https://www.utsubo.com/blog/threejs-vs-babylonjs-vs-playcanvas-comparison
- three.js vs Babylon.js (LogRocket): https://blog.logrocket.com/three-js-vs-babylon-js/
- three.js WebGPURenderer (manual): https://threejs.org/manual/en/webgpurenderer
- Fallback WebGL 2 của WebGPURenderer (three.js forum): https://discourse.threejs.org/t/r3f-webgpu-webgl2-fallback-tree-shaking/87188
- Nén glTF: Draco / Meshopt / KTX2: https://jvinhit.github.io/blog/threejs-16-gltf-compression-draco-meshopt-ktx2/
- Draco không hỗ trợ morph target (PlayCanvas forum): https://forum.playcanvas.com/t/tricks-to-decrease-morph-target-sizes/18628
- Morph target qua texture từ r133 (three.js forum): https://discourse.threejs.org/t/gltf-morph-animation-retention-limits/41762
- Hiệu năng mobile Babylon (bóng đổ): https://forum.babylonjs.com/t/how-to-imporve-performance-on-mobile-more-effectively/49593
- Hướng dẫn tối ưu PlayCanvas: https://developer.playcanvas.com/user-manual/optimization/guidelines/
- Android — tối ưu hình học: https://developer.android.com/games/optimize/geometry
