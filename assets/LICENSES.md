# Third-party asset licenses

Every file from outside the project is listed here: pack, author, source URL, license and which
files the build scripts use. Downloaded packs live in `assets/3d/source/cc0/<pack>/` (one new
folder per pack, each with a `SOURCE.txt`). They are read as data by the Blender scripts; no code
shipped with a pack is ever run.

## Kenney: Furniture Kit 2.0

- Author: Kenney (www.kenney.nl)
- Source: https://kenney.nl/assets/furniture-kit (downloaded 2026-12-03)
- License: Creative Commons Zero (CC0 1.0),
  http://creativecommons.org/publicdomain/zero/1.0/ (copy in
  `assets/3d/source/cc0/kenney_furniture_kit/pack/License.txt`)
- Folder: `assets/3d/source/cc0/kenney_furniture_kit/` (only the GLTF models, license and preview
  images are kept)
- Files used (`pack/Models/GLTF format/<name>.glb`), recoloured onto `assets/palette.hex`:
  - `room_kitchen` (`build_room_kitchen.py`): kitchenFridge, kitchenCabinet, kitchenSink,
    kitchenCabinetUpper, kitchenStove, toaster, plantSmall1, plantSmall2, table
  - `room_bathroom` (`build_room_bathroom.py`): bathtub (baby tub), sideTable (tub stand),
    bookcaseOpenLow (changing table base), rugRounded, bathroomSinkSquare, bathroomMirror,
    plantSmall3
  - `room_sleep` (`build_room_sleep.py`): sideTableDrawers, rugRound, books, bear

## Poly Haven: Rubber Duck Toy

- Author: Plat251 (Poly Haven)
- Source: https://polyhaven.com/a/rubber_duck_toy (downloaded 2026-12-03, glTF 1k)
- License: CC0 1.0, https://polyhaven.com/license
- Folder: `assets/3d/source/cc0/polyhaven_rubber_duck_toy/`
- Files used: `rubber_duck_toy_1k.gltf`, `rubber_duck_toy.bin`,
  `textures/rubber_duck_toy_diff_1k.jpg` (the diffuse map is only sampled to pick palette colours;
  the mesh is decimated and no texture ships)
  - `room_bathroom` (`build_room_bathroom.py`): duck floating in the baby tub

## Newborn care items (`build_items.py`, A5.I)

Sourced by DEV, licences checked 2026-12-03 (details and download URLs in
`assets/3d/source/cc0/ITEMS_SOURCING.md` and each folder's `SOURCE.txt`). Every model is
decimated and recoloured onto `assets/palette.hex`; no source texture ships. Output:
`assets/3d/build/items_newborn.glb` (one top-level node `item_<key>` per item). One draw call per
item except the agreed exceptions `music_mobile` (2: loop + `spin`) and `wet_wipe` (3: pouch + `lid`
+ `wipe`).

| Key | Model | Author | Source | License | Folder / file | Changes |
| --- | --- | --- | --- | --- | --- | --- |
| `milk_bottle` | Baby Bottle (Bottles bundle) | MiniPoly (Poly Pizza) | https://poly.pizza/m/JfV0hnRyAt | CC0 1.0 | `polypizza_bottles/baby-bottle.glb` | recoloured, three measuring ticks added |
| `baby_soap` | Hand Wash Bottle (Bottles bundle) | MiniPoly (Poly Pizza) | https://poly.pizza/m/d4b5btUs1F | CC0 1.0 | `polypizza_bottles/hand-wash-bottle.glb` | recoloured, label band and bubble dots added |
| `diaper_s` | Diaper | Grab3D | https://grab3d.com/models/props/diaper/ | CC0 1.0 | `grab3d_diaper/diaper.glb` | decimated 13 524 → 1 376 triangles, recoloured |
| `rattle` | Baby Rattle | Grab3D | https://grab3d.com/models/toys/baby-rattle/ | CC0 1.0 | `grab3d_baby_rattle/baby-rattle.glb` | decimated 9 326 → 1 376, recoloured |
| `pacifier` | Pacifier | Grab3D | https://grab3d.com/models/props/pacifier/ | CC0 1.0 | `grab3d_pacifier/pacifier.glb` | decimated 9 346 → 1 386, recoloured |
| `music_mobile` | Hanging Baby Mobile | Grab3D | https://grab3d.com/models/toys/mobile-hanging/ | CC0 1.0 | `grab3d_mobile_hanging/mobile-hanging.glb` | decimated 10 424 → 1 438, split into loop + `spin`, recoloured |
| `vitamin_d` | Cosmetic glass dropper bottle 30 mL | Innerscene | https://www.innerscene.com/tools/library/3d-parts/cosmetic-glass-dropper-bottle-30-ml-d40b4f94 | CC0 1.0 | `innerscene_glass_dropper_bottle/cosmetic-glass-dropper-bottle-30-ml.glb` | pipette removed, decimated, recoloured, label band and sun dot added |
| `fever_syrup` | Cough Syrup Bottle | vinish.dev | https://vinish.dev/free-3d-models/medicine-and-pills#cough-syrup-bottle | CC BY 4.0 | `vinish_fever_syrup/cough-syrup-bottle.glb` | syrup and dosing cup removed, decimated, recoloured, plus sign added |
| `warm_blanket` | Patchwork Quilt | vinish.dev | https://vinish.dev/free-3d-models/pillows-and-blankets#patchwork-quilt | CC BY 4.0 | `vinish_warm_blanket/patchwork-quilt.glb` | top cut into a 6 × 6 pastel patchwork, decimated, recoloured |
| `wet_wipe` | Sachet Mockup (adapted by Baby Love: lid rim, flip-top lid, wipe) | vinish.dev | https://vinish.dev/free-3d-models/bag-and-pouch-mockups#sachet-mockup | CC BY 4.0 | `vinish_wet_wipe/wet-wipe.glb` | puffed into a soft pouch, decimated, recoloured, `lid` and `wipe` kept as child nodes |

CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) requires credit in the game's credits:

- "Cough Syrup Bottle" by vinish.dev (https://vinish.dev/free-3d-models/), CC BY 4.0. Modified.
- "Patchwork Quilt" by vinish.dev (https://vinish.dev/free-3d-models/), CC BY 4.0. Modified.
- Based on "Sachet Mockup" by vinish.dev
  (https://vinish.dev/free-3d-models/bag-and-pouch-mockups#sachet-mockup), CC BY 4.0. Adapted by
  Baby Love.

The vaccine vials (`vaccine_hepb`, `vaccine_bcg`) are a lathe profile in `build_items.py`, not a
third-party mesh.

Downloaded but not used by the build: Glass vial 2 mL with crimp cap (Innerscene, CC0,
`innerscene_glass_vial_2ml/`), Old Bottle (MiniPoly, CC0, `polypizza_bottles/old-bottle.glb`),
Folded Blanket (3D Assets, CC0, `3dassets_folded_blanket/`), Towel Stacked (Isa Lousberg, CC0,
`polypizza_towel_stacked/`).

## Meshy: generated motion for the bassinet sleep chain (A4.G3-B)

- Service: Meshy (https://www.meshy.ai), the owner's paid plan, used through the Meshy CLI on
  2026-12-07. Under Meshy's Terms of Service, assets generated on a paid plan belong to the
  account owner and may be used commercially. No third-party mesh or texture: Meshy rigged the
  project's own rest-pose baby mesh (rig task `01a2410c-a9d5-72f1-a168-d0485eb40b26`) and
  generated the motions from text prompts (text-to-motion, prime), then retargeted them to that
  rig (animate).
- Raw downloads, task ids and prompts: `../babylove-wt/_team/meshy/a4g3b/` and
  `a4g3b_ids.json` (kept out of the repo).
- Files used: `assets/3d/scripts/meshy_retarget.py` maps the four Meshy clips onto the Tripo rig
  and writes `assets/3d/build/char_baby_boy_newborn_tripo_v1_meshy.glb` (skeleton + clips
  `meshy_bassinet_idle`, `meshy_fall_asleep`, `meshy_sleep_idle`, `meshy_wake_up`), optimized to
  `public/assets/3d/char_baby_boy_newborn_tripo_v1_meshy.glb`.

## Âm thanh T4.9

Các tệp phát hành nằm trong `public/assets/audio/`. Mỗi hàng ghi một cặp tệp mono 24 kHz, Ogg Vorbis (28 kb/s mục tiêu) và AAC/M4A (32 kb/s mục tiêu). Cả hai bản đều dùng giấy phép [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Cười, khúc khích, mếu và khóc dùng tiếng chuông hoặc tiếng bật cách điệu vì chưa tìm được bộ giọng em bé CC0 phù hợp.

| Tệp Ogg / M4A | Dùng cho | Nguồn và tệp gốc | Giấy phép | Ogg (byte) | M4A (byte) |
| --- | --- | --- | --- | ---: | ---: |
| `laugh.ogg` / `laugh.m4a` | Cười cách điệu | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `glass_001.ogg`, ba nốt đi lên | CC0 1.0 | 4,418 | 3,085 |
| `giggle.ogg` / `giggle.m4a` | Khúc khích cách điệu | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `pluck_002.ogg`, ba nốt ngắn | CC0 1.0 | 4,553 | 2,426 |
| `pout.ogg` / `pout.m4a` | Mếu cách điệu | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `pluck_002.ogg`, hai nốt đi xuống | CC0 1.0 | 4,578 | 2,739 |
| `cry.ogg` / `cry.m4a` | Khóc ngắn cách điệu | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `glass_001.ogg`, ba nốt đi xuống | CC0 1.0 | 5,213 | 5,157 |
| `suckle.ogg` / `suckle.m4a` | Bú | [Liquid Bottle Drink Set · qubodup](https://opengameart.org/content/liquid-bottle-drink-set). `swallow-01.flac`, `swallow-03.flac`, `swallow-04.flac` | CC0 1.0 | 8,410 | 9,320 |
| `chew.ogg` / `chew.m4a` | Nhai và nuốt | [7 Eating Crunches · StarNinjas và Tito](https://opengameart.org/content/7-eating-crunches), [Liquid Bottle Drink Set · qubodup](https://opengameart.org/content/liquid-bottle-drink-set). `crunch.3.ogg` và `swallow-01.flac` | CC0 1.0 | 8,028 | 6,939 |
| `scrub.ogg` / `scrub.m4a` | Bọt và chà | [40 CC0 water / splash / slime SFX · rubberduck](https://opengameart.org/content/40-cc0-water-splash-slime-sfx), [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `bubble_01.ogg` và `scratch_001.ogg` | CC0 1.0 | 5,846 | 3,133 |
| `shower.ogg` / `shower.m4a` | Vòi sen | [40 CC0 water / splash / slime SFX · rubberduck](https://opengameart.org/content/40-cc0-water-splash-slime-sfx). `loop_water_03.ogg` | CC0 1.0 | 18,972 | 15,661 |
| `light_on.ogg` / `light_on.m4a` | Bật đèn | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `toggle_001.ogg` | CC0 1.0 | 3,886 | 1,661 |
| `light_off.ogg` / `light_off.m4a` | Tắt đèn | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `toggle_002.ogg` | CC0 1.0 | 3,969 | 1,688 |
| `ui.ogg` / `ui.m4a` | Chạm nút UI | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `click_001.ogg` | CC0 1.0 | 3,768 | 1,512 |
| `buy.ogg` / `buy.m4a` | Tiếng ting khi mua | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `glass_002.ogg` và `glass_001.ogg` | CC0 1.0 | 3,989 | 2,244 |
| `coin.ogg` / `coin.m4a` | Nhận xu | [Coin Drop · Vinrax](https://opengameart.org/content/coin-drop). `coin_drop.wav` | CC0 1.0 | 6,935 | 7,095 |
| `level.ogg` / `level.m4a` | Lên level | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `confirmation_004.ogg` và `glass_001.ogg` | CC0 1.0 | 4,564 | 3,628 |
| `wipe.ogg` / `wipe.m4a` | Chà khăn ướt | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `scratch_003.ogg` | CC0 1.0 | 4,313 | 1,737 |
| `diaper.ogg` / `diaper.m4a` | Thay bỉm | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `close_002.ogg` và `pluck_002.ogg` | CC0 1.0 | 4,933 | 2,379 |
| `touch.ogg` / `touch.m4a` | Phản ứng chạm nhẹ | [Interface Sounds · Kenney](https://opengameart.org/content/interface-sounds). `drop_001.ogg` | CC0 1.0 | 3,840 | 1,567 |
| `day.ogg` / `day.m4a` | Nhạc ngày | [Calm Loop · wipics](https://opengameart.org/content/calm-loop). `Relaxing.mp3` (tệp tải `Relaxing_0.mp3`) | CC0 1.0 | 78,081 | 80,450 |
| `lullaby.ogg` / `lullaby.m4a` | Nhạc ru | [Lullaby · Alex McCulloch (Pro Sensory)](https://opengameart.org/content/lullaby-0). `Baby Song.wav`, đoạn mở đầu nối chéo 0,7 giây | CC0 1.0 | 53,240 | 57,688 |

Hiệu ứng cộng lại **100,215 byte Ogg**, **71,971 byte M4A**, hoặc **172,186 byte** nếu cộng cả hai định dạng. Cả thư mục gồm hai bản nhạc và các bản dự phòng là **441,645 byte**. Game tải âm theo yêu cầu sau thao tác đầu tiên, thử Ogg trước và tải M4A nếu cần. Nhạc ngày và nhạc ru tải sau khi vào game và đến trạng thái tương ứng.
