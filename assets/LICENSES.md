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
