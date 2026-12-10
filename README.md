# Black Hole 3D Visualizer (`pyxel.cube`)

A real-time pseudo-3D black hole visualizer built with **Pyxel 3.0's `pyxel.cube` 3D API**, featuring gravitational lensing, a swirling accretion disk, glowing infalling particles, and a lensed starry sky with the Milky Way.

Pyxel 3.0 の 3D API（`pyxel.cube`）を使い、ブラックホール（事象の地平面・2重フォトンリング・重力レンズで上下に回り込む降着円盤・摩擦発光しながら渦巻き落下する3D粒子・重力レンズで歪む星空と天の川／星雲）をリアルタイムで可視化するビジュアライザーです。

- Resolution / 解像度: `384×216` (16:9, ×3 display scale)
- Target Frame Rate / 目標 FPS: `30 FPS`

---

## Play in Browser / ブラウザで遊ぶ

After pushing this repository to GitHub (`Warfarin5mg/pyxel_blackhole`), you can run it directly in a browser via Pyxel Web Launcher:  
GitHub (`Warfarin5mg/pyxel_blackhole`) に公開後は、Pyxel Web Launcher からブラウザ上で直接実行できます：

- https://kitao.github.io/pyxel/wasm/launcher/?play=Warfarin5mg.pyxel_blackhole.blackhole

---

## Requirements / 動作要件

- **Pyxel 3.0.0 or later** (`pyxel.cube` is required; Pyxel 2.x is not supported)  
  **Pyxel 3.0.0 以上**（`pyxel.cube` を使用するため、Pyxel 2.x 系では動作しません）
- Python 3.8+

---

## How to Run / 起動方法

```bash
# Run from Python script / スクリプトを直接実行
python blackhole.py
# or / または
pyxel run blackhole.py

# Run from packaged .pyxapp / パッケージ済みアプリを実行
pyxel play blackhole.pyxapp
```

---

## Controls / 操作方法

| Action / 操作 | Key / Mouse |
|---|---|
| Rotate camera (360° yaw & pitch) / カメラ回転 | **Left Mouse Drag** (or `←` / `→`, `A` / `D`) |
| Adjust camera pitch / カメラ仰角（ピッチ）操作 | `PageUp` / `PageDown` |
| Roll camera / カメラロール回転（傾き） | `Q` / `E` |
| Zoom in / out / ズーム | **Mouse Wheel** (or `↑` / `↓`, `W` / `S`) |
| Switch color palette / パレット切替 | `1` / `2` / `3` (or `P` / `SPACE`) |
| Toggle infalling particles / 摩擦発光粒子 ON/OFF | `T` |
| Toggle Milky Way & nebula / 天の川・星雲 ON/OFF | `N` |
| Toggle camera auto-orbit / カメラ自動公転 ON/OFF | `O` |
| Reset camera angle / 視点リセット | `R` |
| Toggle HUD / HUD 表示 ON/OFF | `H` |
| Quit (Desktop) / 終了（デスクトップ版） | `ESC` |

---

## Color Palettes / 3つのカラーパレット

1. **`[1] PYXEL STANDARD`**: Retro look using Pyxel's default 16 colors unmodified / Pyxel 標準 16 色をそのまま使ったレトロ表現
2. **`[2] M87 BLAZE`**: 16-color blackbody-inspired blaze from deep crimson to scorching orange and gold / 深紅・灼熱オレンジ・黄金・白系フォトンリングによる黒体放射 16 色
3. **`[3] GARGANTUA`**: Cinematic white-based palette with slate gray and pale champagne highlights / スレートグレー・淡いシャンパン・ミルキーホワイト〜純白による映画的 16 色

---

## Credits & Development / クレジット・開発経緯

- **Concept, Direction & Customization**: Warfarin5mg
- **Implementation (Code)**: Gemini (Google)

The visual concept, physical/artistic direction, and palette adjustments were designed by **Warfarin5mg**, and the source code was implemented by **Gemini**.  
本作は **Warfarin5mg** がビジュアルのアイデア・演出方針・調整指示を行い、実際のコーディングを **Gemini** が担当して制作しました。

---

## Files / ファイル構成

| File | Description |
|---|---|
| `blackhole.py` | Main 3D scene (`pyxel.cube`), gravitational lensing deformation, particle simulation, and UI |
| `palettes.py` | 3 color palettes and brightness ramp definitions |
| `blackhole.pyxapp` | Packaged Pyxel application for `pyxel play` and Pyxel Web Launcher |
| `LICENSE` | MIT License |
| `README.md` | Documentation |

---

## License / ライセンス

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
