"""palettes.py の単体テスト（Pyxel 起動不要の純 Python テスト）"""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from palettes import PALETTES, PYXEL_STD_COLORS


def test_palette_order_and_default() -> None:
    assert len(PALETTES) == 3
    assert [(p["key_label"], p["id"], p["name"]) for p in PALETTES] == [
        ("1", "gargantua", "GARGANTUA"),
        ("2", "gemini", "M87 BLAZE"),
        ("3", "pyxel_std", "PYXEL STANDARD"),
    ]


def test_palette_colors_and_indices_are_valid() -> None:
    for pal in PALETTES:
        colors = pal["colors"]
        assert len(colors) == 16
        assert all(isinstance(c, int) and 0x000000 <= c <= 0xFFFFFF for c in colors)

        for key in ("disk_ramp", "cool_ramp", "particle_hot", "star_cols", "nebula_cols"):
            ramp = pal[key]
            assert len(ramp) > 0
            assert all(isinstance(idx, int) and 0 <= idx < 16 for idx in ramp)

        for key in ("photon_inner", "photon_outer", "ui_accent", "ui_dim"):
            idx = pal[key]
            assert isinstance(idx, int) and 0 <= idx < 16


def test_pyxel_standard_colors_unmodified() -> None:
    assert len(PYXEL_STD_COLORS) == 16
    assert len(set(PYXEL_STD_COLORS)) == 16
    assert PYXEL_STD_COLORS[0] == 0x000000
    assert PYXEL_STD_COLORS[-1] == 0xEDC7B0
