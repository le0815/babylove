# HANDOVER — Baby Love (chuyển máy, 2026-12-08)

> Bản này nằm trên `main` để dễ thấy khi clone. Việc mới nhất ở nhánh `feat/four-screens`: hãy `git worktree add ../babylove-wt/feat-four-screens feat/four-screens` và làm việc ở đó (thư mục `docs/team/` chỉ có trên nhánh đó).

File này dành cho Claude Code ở máy mới. Đọc hết file này trước, sau đó đọc `CLAUDE.md`, `CONVENTIONS.md`, `TASKS.md`, `GDD.md`, `docs/TECH_3D.md`, `docs/ART_3D.md`.
Chủ dự án viết tiếng Việt và gọi Claude là "cậu"; Claude xưng "tớ". Trả lời bằng tiếng Việt, ngắn gọn, thẳng thắn.

## 1. Dự án là gì

Baby Love là game nuôi em bé chạy trên trình duyệt, giao diện tiếng Việt. Game làm bằng three.js (WebGL 2), có lớp HTML/CSS phủ trên. Đây là đồ án sinh viên của chủ dự án.

- **Mục tiêu chất lượng:** đồ hoạ và cảm giác tương tác ngang My Talking Tom. Chỉ học kỹ thuật và nhịp, mọi art đều tự làm, không chép nhân vật, art hay UI của họ.
- **Bản demo hiện tại:** 4 màn, chuyển bằng 4 nút icon ở đáy màn hình.
  - **Nhà:** bé đứng.
  - **Ăn:** ghế ăn cao.
  - **Tắm/Vệ sinh:** chậu tắm và bàn thay tã.
  - **Ngủ:** nôi, camera nhìn từ trên xuống, có đèn ngủ.
- **Nhân vật chuẩn:** `boy-v1`, tạo bằng Tripo rồi auto-rig (51 xương, có ngón tay).
  - Đã có sẵn 9 kiểu bé khác (girl-v1, boy/girl-h1..h4), nhưng **chưa làm** theo ưu tiên của chủ dự án: gameplay, đồ hoạ và boy-v1 phải xong trước.

## 2. Repo, nhánh, worktree

- **Remote:**
  - `github` là repo GitHub private, là remote chính.
  - `origin` là thư mục cloudfly cũ, **không dùng**.
- **`main`:** ở `d98a494`, cũ. **Toàn bộ việc mới nằm ở nhánh `feat/four-screens`**, đi trước main 57+ commit, chưa merge. Chỉ merge khi chủ dự án duyệt.
- **Cấu trúc thư mục ở máy cũ:**
  - Repo chính: `~/Documents/babylove`, đang ở nhánh main.
  - Mỗi task có một worktree ở `~/Documents/babylove-wt/<slug>`.
  - Worktree đang làm: `~/Documents/babylove-wt/feat-four-screens`.
- **Các nhánh art cũ đã merge, có thể bỏ qua:** art/baby-gestures, art/baby-poses, art/items-cc0, art/pose-fix, art/rooms-cc0, art/tripo-babies, feat/tripo-scene.
- **Dựng lại ở máy mới:**
  ```sh
  git clone <github-url> ~/Documents/babylove && cd ~/Documents/babylove
  git remote rename origin github        # để tên remote khớp tài liệu
  git worktree add ../babylove-wt/feat-four-screens feat/four-screens
  cd ../babylove-wt/feat-four-screens && npm install
  npm run build && npm test && npm run lint && npm run coverage && npm run smoke
  ```
  Kết quả lúc bàn giao: build, lint, coverage (core 100/99.3/100/100) và smoke đều qua, **201/201 test**.

## 3. Cấu trúc team (quy tắc bắt buộc)

| Vai | Ai | Làm gì |
|---|---|---|
| LEAD | Claude (phiên chính) | Chia việc, viết brief, review (tự chụp ảnh và xem), chạy build/test, commit, push, merge, viết docs. **Không tự viết code src/**. |
| DEV | Codex CLI | Viết **toàn bộ code** (src/, tests/, scripts/), kể cả sửa nhỏ. Codex không commit được trong worktree, nên LEAD commit. |
| ART | Subagent Claude (`general-purpose`, model opus) | Blender headless, Meshy, xử lý asset. **Không được sửa src/ hay tests/**. |
| Chủ dự án | — | Duyệt theo milestone. Hỏi họ khi yêu cầu gameplay chưa rõ, hoặc khi cần đổi công cụ hay môi trường. |

**Cách giao việc cho DEV (Codex):**
```sh
node ~/.claude/plugins/cache/openai-codex/codex/<ver>/scripts/codex-companion.mjs task --write --fresh \
  --model gpt-6.2-sol --effort high --cwd <worktree> --prompt-file <brief.md>
```
- **Model:** dùng `gpt-6.2-sol`. **Chỉ dùng `gpt-6.2-astra` khi chủ dự án yêu cầu rõ**, thường để review read-only.
- **Hủy job:** chạy `codex-companion.mjs cancel --cwd <wt>`.
- **Chạy job:** trong REPL, chạy lệnh trên ở nền với timeout ngắn rồi đợi thông báo hoàn tất.
- **Plugin openai-codex 1.0.6:** máy cũ đã sửa `codex-companion.mjs` (khoảng dòng 491): job write dùng sandbox `danger-full-access` thay cho `workspace-write`, vì chủ dự án cho Codex toàn quyền. Ở máy mới phải sửa lại, nếu không Codex không chạy được vite, Chrome hay assets.
- **Brief:** nằm ở `docs/team/briefs/` (bản sao từ `~/Documents/babylove-wt/_team/briefs/` ở máy cũ). Ở máy mới, viết brief vào `../babylove-wt/_team/briefs/` hoặc vào thư mục đó.

**Cách giao việc cho ART:** gọi `Agent({subagent_type:'general-purpose', model:'opus', prompt:'Read and execute the brief at <path>'})`.
- Nhiều agent dùng chung Blender thì luôn chạy qua khoá:
  `flock /tmp/claude-1000/blender.lock flatpak run org.blender.Blender -b --factory-startup -P <script abs> -- ...`
- Mỗi brief ART phải yêu cầu ART tự render sheet review và tự xem.

**Quy tắc khác:**
- **Push ngay sau mỗi commit**, kể cả trên nhánh feat hoặc art.
- Commit message theo Conventional Commits, viết tiếng Anh.
- LEAD phải tự soát hình ảnh trước khi báo xong: chụp cận 3× mặt, tay, chân, tai; coi mọi chỗ bất đối xứng là lỗi.
- Báo cáo trung thực: chưa đạt thì nói chưa đạt.
- Ghi nguồn mọi asset bên ngoài vào `assets/LICENSES.md` và `CREDITS.md`. Giấy phép không quan trọng vì là đồ án sinh viên, nhưng vẫn phải ghi nguồn.

## 4. Công cụ cần cài ở máy mới

- **Node:** máy cũ dùng v26 qua nvm, tối thiểu Node 20+.
- **Chrome:** Playwright 1.65.2 với `channel:'chrome'` và SwiftShader (`--use-angle=swiftshader --enable-unsafe-swiftshader`). Không có ffmpeg của Playwright nên **không dùng recordVideo**; quay bằng CDP `Page.startScreencast` (xem `playwright-report/t413/capture.mjs` hoặc `docs/team/tools/`).
- **Blender 5.3:** cài qua flatpak (`org.blender.Blender`), chạy headless. Script là nguồn gốc của asset: `assets/3d/scripts/`.
- **Codex CLI và plugin Claude Code `openai-codex`:** cài vào `~/.local/bin/codex`, rồi sửa sandbox như mục 3.
- **Meshy CLI:** `meshy` (cài bằng npm global) cùng skill `meshy-3d-generation`. Gói trả phí 1100 credit/tháng. Lúc bàn giao **còn khoảng 643 credit**.
  - Cần API key của chủ dự án; **hỏi chủ dự án**, không tự tìm.
- **Tripo:** dùng qua MCP `tripo` (tài khoản Studio của chủ dự án). ID và prompt của các model nằm trong `docs/team/tripo/results.json`.
- **Android:** chủ dự án tự bật adb wireless khi cần. Trên máy có game tham khảo My Talking Tom (`com.outfit7.mytalkingtomfree`).

## 5. Khôi phục memory của Claude

Máy cũ lưu memory tự động ở `~/.claude/projects/-home-max-Documents-babylove/memory/`. Bản sao nằm trong `docs/team/claude-memory/`.

Ở máy mới, chép các file đó vào thư mục memory của project. Tên thư mục là đường dẫn repo với `/` thay bằng `-`; nếu repo không còn ở `~/Documents/babylove` thì tên thư mục sẽ khác.

Các điểm quan trọng nhất trong memory:
- **Ưu tiên:** boy-v1, gameplay và đồ hoạ trước. Chưa làm các kiểu bé khác.
- **Biểu cảm mặt:** đổi texture (chủ dự án đã chốt), **không dùng morph hay shape key**.
- **Mô hình:** không tự dựng trong Blender nữa. Bé lấy từ Tripo, phòng và đồ vật lấy từ thư viện miễn phí hoặc CC0. Blender chỉ dùng để xử lý file, pose và clip.
- **Hình ảnh:** soft 3D, không viền, không dùng micro, chỉ tương tác bằng chạm. Ngân sách: ≤ 60 draw call, ≤ 80k tam giác, tải lần đầu ≤ 8 MB, không bóng realtime, không post-processing. **Không bao giờ dùng Draco.**
- **Codex:** dùng sol, astra chỉ khi được yêu cầu.

## 6. Tiến độ (tính đến 2026-12-08)

**Đã xong trên `feat/four-screens`, đã push:**

| Commit | Task | Nội dung |
|---|---|---|
| e417312 | T4.6 | HUD, cửa hàng 4 tab, EXP/xu, toast lên level |
| 7398539 | T4.7 | Màn chào, tạo bé, hướng dẫn, quà 7 ngày, màn kết thúc, luật ngủ/thức, save **v5** |
| 27e501c | T4.8 | Tắm (bọt, vòi sen), khăn ướt, thay bỉm, độ bẩn, chạm để cho ăn |
| 3498140 | T4.9 | Âm thanh CC0, cài đặt, nhu cầu và khóc, `npm run smoke` |
| 56fb274 | QA | Báo cáo QA chuyển động lần 2: kết luận CHƯA ĐẠT, dẫn tới T4.10–T4.13 |
| 6571637 | T4.10 | Phản ứng chạm ở mọi màn; bé nhìn theo ngón tay (đầu ±20° ngang, ±13° dọc) |
| bfd65c2 | A4.F1 | 7 texture biểu cảm: happy, cry, pout, sleepy, yawn, suck, surprise (`tripo_expressions.py`) |
| 5095960 | T4.11 | Gắn biểu cảm (`core/face.ts`, `FaceTextures.ts`), chớp mắt, chuyển ngủ/thức |
| 24aa3fd | A4.G2 | 27 clip phản ứng additive theo tư thế (`react_<key>[_seat\|_tub\|_lie\|_sleep]`) và node `bottle_grip` |
| 93fd331 | T4.12 | Phát clip phản ứng theo tư thế; bình sữa gắn vào tay |
| 37dbea1 | A4.G3-A | Clip Blender: `bassinet_idle` (+_b/_c), `fall_asleep`, `wake_up`; sửa tay run khi ngủ |
| 0506de7 | A4.G3-B | Chuỗi ngủ Meshy, retarget sang rig Tripo: `char_baby_boy_newborn_tripo_v1_meshy.glb` |
| b4de596 | T4.13 | Chuỗi ngủ ở nôi và tham số URL `?meshy=` |
| 0551a08 | A4.G4-C | Bộ clip toàn Meshy: `char_baby_boy_newborn_tripo_v1_meshy_all.glb` (29 clip) |

**Tham số URL `meshy`** (chọn bộ hoạt ảnh của bé, cấu hình ở `src/config/clipSets.ts` và `src/core/clipSet.ts`):
- **`?meshy=false`** (mặc định): toàn bộ clip agent làm bằng Blender, nằm trong `char_baby_boy_newborn_tripo_v1.glb` (giới hạn 1,7 MB).
- **`?meshy=true`:** như mặc định, riêng chuỗi ở nôi (thức → ngủ → dậy) dùng Meshy.
- **`?meshy=all`:** toàn bộ clip từ Meshy. Clip phản ứng là one-shot toàn thân; vai nào Meshy không có clip thì dùng bản mặc định.
- **`?debug=1`:** hiện fps, draw call và bộ clip đang dùng.

Hook dev trong `window.__babylove`: `go(screen)`, `bathMode('tub'|'changing')`, `setLamp`, `playIdle`, `idleClip`, `clipTime`, `reaction`, `reactionPath`, `face`, `forceFace`, `clipSet`, `screenPointOf('hit_head')`, `setStat`, `grant*`.
- Muốn bỏ qua phần hướng dẫn khi test: nạp `tests/fixtures/save-v4.json` vào `localStorage['babylove.save']` (có migration lên v5), rồi bấm "Tiếp tục", "Nhận quà", "Đã hiểu".

## 7. Đang chờ, việc tiếp theo

1. **Chờ chủ dự án** chơi thử 3 bộ `?meshy=false|true|all` và chọn bộ hoạt ảnh. Trước đó họ đã báo hai lỗi: tay giật khi đi ngủ, tay buông thõng trong nôi. Cả hai đã sửa ở cả hai bộ.
2. **Điểm yếu đã biết:**
   - **meshy=all:**
     - Khi cười, đầu ngửa và xoay rất mạnh (laugh_stand, laugh_highchair, laugh_tub, yawn_stand, cry_highchair), dù đã giảm một nửa.
     - Ở bàn thay tã, chân duỗi thẳng và hơi giãn.
     - stand_look, kick_stand, soothe_stand cử động rất nhẹ.
     - Không có clip đá chân trong chậu.
     - Ở ghế ăn, tay có lúc lún vào khay khoảng 9 mm.
     - soothe_lie: lưng nhấc khỏi nệm khoảng 22 mm.
   - **meshy=true:** cẳng tay lún khoảng 12 mm vào bụng.
   - **Blender:**
     - Tay bé chỉ dài khoảng 74 mm, nên không chạm được mặt: dụi mắt phải đổi thành dụi má, bình sữa phải thu nhỏ.
     - Các clip idle nền (stand, lie, highchair) biên độ nhỏ.
   - **Biểu cảm:**
     - Lông mày và nụ cười gốc được nặn vào mesh, nên nhìn rất gần vẫn thấy mờ.
     - Texture biểu cảm giảm xuống 768 px để nhẹ bộ nhớ GPU.
3. **Chưa test trên Android thật**, chưa đo fps.
4. **Việc trong TASKS.md:**
   - Thời tiết, tủ thuốc và bệnh (M2).
   - Bé gái và các kiểu bé khác (để sau).
   - Chủ dự án duyệt rồi merge `feat/four-screens` vào `main`.

## 8. Asset và pipeline Meshy

- **Rig Meshy:** 24 xương, không có ngón tay. Muốn rig phải dùng mesh T-pose quay về glTF +Z: `docs/team/meshy/tpose.py` xuất mesh này từ `assets/3d/build/tripo/boy-v1-tex.glb`.
  - Task rig cũ `01a2410c…` **đã hết hạn**. Làm clip mới phải rig lại, mất 5 credit.
- **Giá:** text-to-motion prime 10 credit, swift 3 credit (cho ra BVH, chất lượng kém hơn), áp chuyển động lên rig (animate) 3 credit.
- **Retarget:** `assets/3d/scripts/meshy_retarget.py` (CLI `--clips name=raw.glb[:pose[:loop|:start>end]]`, các tùy chọn `trim=`, `neck=`, `blend=`) và `meshy_room_review.py`.
- **Task ID và prompt:** `docs/team/meshy/*_ids.json`.
- **File GLB thô của Meshy** (khoảng 400 MB ở `~/Documents/babylove-wt/_team/meshy/` máy cũ) **không đưa lên git**. Bản sao đầy đủ nằm trên network drive `/home/max/cloudfly/work/Personal/babylove/assets/` (meshy/, tripo/, work/, game/; xem README.md trong đó). Có thể tải lại từ Meshy theo task ID.
- **Tối ưu file:** pipeline chung là `npm run assets:3d` (meshopt). Khi chỉ cần tối ưu một file thì dùng `optimizeDocument` trong `scripts/assets3d.ts`.
- **Kiểm tra asset:** `tests/assets` kiểm từng GLB trong manifest theo hợp đồng ở `src/config/assets.ts`. GLB chỉ chứa animation (`*_meshy*`) dùng hợp đồng riêng.

## 9. Tài liệu trong docs/team/

| Đường dẫn | Nội dung |
|---|---|
| `briefs/` | Mọi brief đã giao cho DEV và ART. Dùng làm mẫu khi viết brief mới. |
| `tools/` | Script CDP và Playwright cũ để chụp, chạm, đo. |
| `claude-memory/` | Memory của Claude, chép theo mục 5. |
| `tripo/` | ID và prompt Tripo, ảnh so sánh kiểu tóc. |
| `meshy/` | Task ID Meshy, script tpose/orient/review. |
| `TEAM_STATE_2026-12-01.md` | Trạng thái team cũ, chỉ để tham khảo lịch sử. |

Ảnh QA nằm trong `assets/previews/3d/`, các thư mục chính: `motion-review-2/`, `expressions/`, `reactions/`, `sleep/`, `meshy-sleep/`, `meshy-all/`. Ảnh chụp trong game của DEV nằm trong `playwright-report/`; thư mục này bị gitignore nên không có trên git.
