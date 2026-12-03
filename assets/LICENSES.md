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
