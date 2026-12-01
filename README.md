# Baby Love

A cute baby-raising web game in the style of a virtual pet (Vietnamese UI).

3D in the browser with three.js (WebGL 2) + HTML/CSS UI, built on the pure game logic in `src/core/` (GDD v2.x).

## Documents
- [GDD.md](GDD.md) — game design (v2.x: 3D, core care interactions, 24 h absence reset)
- [docs/TECH_3D.md](docs/TECH_3D.md) — 3D technical design, budgets, migration plan
- [docs/ART_3D.md](docs/ART_3D.md) — 3D art bible: style, rig, morph targets, clips, export
- [docs/PLAYTEST_MY_TALKING_TOM.md](docs/PLAYTEST_MY_TALKING_TOM.md) — reference playtest notes (internal)
- [CONVENTIONS.md](CONVENTIONS.md) — workflow and code/asset rules
- [TASKS.md](TASKS.md) — task board

## Chạy thử

Cần Node 20 trở lên và một trình duyệt hỗ trợ WebGL 2 (Chrome, Edge, Firefox, Safari).

```sh
npm install
npm run dev
```

Mở http://127.0.0.1:5173/ . Thêm `?debug=1` (http://127.0.0.1:5173/?debug=1) để hiện bảng fps, draw call, tam giác, cử chỉ và phản ứng. Trên máy tính, khung game dọc 9:16 nằm giữa màn hình; dùng chuột thay ngón tay.

### Tương tác với bé
| Thao tác | Bé phản ứng |
|---|---|
| Chạm đầu | cười, lấp lánh |
| Chạm má | khúc khích, má lún |
| Chạm bụng / ngực | khúc khích, co người |
| Chạm tay | nắm tay |
| Chạm chân | đạp chân |
| Vuốt chậm qua đầu hoặc người | vuốt ve: nhắm mắt, cười, nghiêng đầu theo tay, thả tim |
| Giữ ngón tay 2 giây | dỗ (bé dịu lại, nín khóc) |
| Chạm dồn dập | mếu, chọc tiếp thì khóc |
| Kéo ngón tay quanh màn hình | bé nhìn theo |
| Chạm đèn ngủ | tắt đèn: bé ngủ trong nôi; nút **Bật đèn** để đánh thức |

### Bản build và chạy trên điện thoại
```sh
npm run build              # ra thư mục dist/ (static, host ở đâu cũng được)
npm run preview            # xem bản build ở http://127.0.0.1:4173/
```
Thử trên Android qua USB/adb: `adb reverse tcp:4173 tcp:4173` rồi mở `http://127.0.0.1:4173/?debug=1` trong Chrome trên điện thoại.
Cùng mạng Wi-Fi: `npm run preview -- --host 0.0.0.0` rồi mở `http://<IP máy tính>:4173` trên điện thoại.

### Lệnh khác
```sh
npm test           # unit test (Vitest)
npm run lint       # ESLint + Prettier
npm run coverage   # độ phủ test src/core (≥ 90%)
npm run assets:3d  # tối ưu .glb từ assets/3d/build/ vào public/assets/3d/
```
Mô hình 3D dựng bằng script Blender 5.3 trong `assets/3d/scripts/` (xem docs/ART_3D.md §13).
