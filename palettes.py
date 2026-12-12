"""
ブラックホール・ビジュアライザー — 3パレット定義モジュール

以下の3パターンをキーボード（1/2/3 または P/SPACE）でリアルタイムに切り替えられます：
  1. ガルガンチュア          : ホワイト基調〜シャンパン＆スレート系の16色
  2. Gemini オススメパレット : 現代天体観測＋相対論的黒体放射を意識した灼熱シネマティック16色
  3. Pyxel 標準パレット      : Pyxel デフォルト16色を一切変更せずレトロに表現
"""

from __future__ import annotations

import pyxel

# Pyxel 標準パレットの24bit RGB値（起動時のデフォルトを厳密に保持）
PYXEL_STD_COLORS: list[int] = [
    0x000000,  # 0: 黒
    0x2B335F,  # 1: 濃紺
    0x7E2072,  # 2: 深紫
    0x19959C,  # 3: 青緑
    0x8B4852,  # 4: 暗赤茶
    0x395C98,  # 5: 紺青
    0xA9C1FF,  # 6: アイスブルー
    0xEEEEEE,  # 7: 白
    0xD4186C,  # 8: 紅
    0xD38441,  # 9: 橙茶
    0xE9C35B,  # 10: 黄
    0x70C6A9,  # 11: ミント
    0x7696DE,  # 12: 空色
    0xA3A3A3,  # 13: 灰
    0xFF9798,  # 14: 桃
    0xEDC7B0,  # 15: ピーチ
]

# Gemini オススメ：深宇宙ブラック → 深紅 → 灼熱オレンジ → 黄金 → 純白
GEMINI_COLORS: list[int] = [
    0x000000,  # 0: 漆黒（宇宙・事象の地平面）
    0x120914,  # 1: 深宇宙の暗影
    0x2C111E,  # 2: 暗赤紫（最外縁の冷えた塵）
    0x5A1C22,  # 3: 深紅（外縁ガス）
    0x943422,  # 4: 溶岩レッド
    0xCC5B24,  # 5: 灼熱オレンジ
    0xF08F38,  # 6: 明るい炎オレンジ
    0xF8C66A,  # 7: 黄金プラズマ
    0xFFF0C4,  # 8: 高温クリーム白
    0xFFFFFF,  # 9: 純白（最高温・外縁フォトンリング）
    0x1D2D50,  # 10: 遠景の青い星雲
    0x6A7AA8,  # 11: 遠景の淡い青い星
    0x9BC8FF,  # 12: 遠景の明るい青い星
    0xBEB8B2,  # 13: 控えめな白グレー（内側フォトンリング）
    0x6A6E82,  # 14: 淡い星・HUD控えめ色
    0xB8C4D8,  # 15: HUD標準テキスト
]

# ガルガンチュア：ホワイト基調に淡いシャンパン＆クールグレーを添えた映画的16色
GARGANTUA_COLORS: list[int] = [
    0x000000,  # 0: 漆黒（宇宙・事象の地平面）
    0x18161E,  # 1: 極暗チャコール（影の縁）
    0x35303A,  # 2: 暗めのスレートグレー
    0x5E555E,  # 3: 落ち着いたスモーキーグレー
    0x8E8285,  # 4: ミディアムグレージュ（円盤の中暗層）
    0xBBB0AE,  # 5: 淡いシャンパンシルバー
    0xDDD4D0,  # 6: ペールシャンパンホワイト（円盤主発光）
    0xEFEAE8,  # 7: 明るいミルキーホワイト
    0xF7F5FC,  # 8: ほのかなクールホワイト（重力レンズアーチ）
    0xFFFFFF,  # 9: 純白（アーチ最明部・外縁フォトンリング）
    0x333554,  # 10: 暗い青紫（背景の微かな星）
    0xB8B5C0,  # 11: 控えめな白グレー（内側フォトンリング）
    0xA5AEE0,  # 12: 背景の淡い青い星
    0xE9E7F4,  # 13: 柔らかなクール白ハイライト
    0x847F90,  # 14: HUD控えめ色
    0xE6E4F0,  # 15: HUD標準テキスト
]

# 各パレットの役割マッピング（論理輝度ランプ 0..9 と特殊用途色）
#   disk_ramp: [暗 -> 明] の8〜9段階（降着円盤テクスチャ＆摩擦粒子の温度色）
#   cool_ramp: レンズアーチ最明部の白熱ハイライト
#   photon_inner / photon_outer: 事象の地平面ギリギリの極細2重フォトンリング色（白系統一）
#   star_cols: 背景の星の色群
#   nebula_cols: 天の川沿いの微かな星雲ダスト点描に使う最暗色群
PALETTES: list[dict] = [
    {
        "id": "gargantua",
        "key_label": "1",
        "name": "GARGANTUA",
        "colors": GARGANTUA_COLORS,
        "disk_ramp": [0, 1, 2, 3, 5, 6, 7, 13, 8, 9],
        "cool_ramp": [0, 5, 7, 13, 8, 9],
        "photon_inner": 11,
        "photon_outer": 9,
        "particle_hot": [4, 5, 6, 7, 8, 9],
        "star_cols": [10, 14, 12, 15, 9],
        "nebula_cols": [1, 1, 10],
        "ui_accent": 6,
        "ui_dim": 14,
    },
    {
        "id": "gemini",
        "key_label": "2",
        "name": "M87 BLAZE",
        "colors": GEMINI_COLORS,
        "disk_ramp": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
        "cool_ramp": [0, 4, 6, 7, 8, 9],
        "photon_inner": 13,
        "photon_outer": 9,
        "particle_hot": [4, 5, 6, 7, 8, 9],
        "star_cols": [10, 14, 12, 15, 9],
        "nebula_cols": [1, 10, 10],
        "ui_accent": 7,
        "ui_dim": 14,
    },
    {
        "id": "pyxel_std",
        "key_label": "3",
        "name": "PYXEL STANDARD",
        "colors": PYXEL_STD_COLORS,
        "disk_ramp": [0, 1, 2, 4, 4, 9, 10, 15, 7],
        "cool_ramp": [0, 4, 9, 15, 15, 7],
        "photon_inner": 13,
        "photon_outer": 7,
        "particle_hot": [4, 9, 10, 15, 7],
        "star_cols": [1, 5, 13, 6, 7],
        "nebula_cols": [1, 1, 5],
        "ui_accent": 10,
        "ui_dim": 13,
    },
]


def apply_palette(idx: int) -> dict:
    """指定インデックスのパレットを pyxel.colors へ適用して定義辞書を返す"""
    pal = PALETTES[idx % len(PALETTES)]
    for i, rgb in enumerate(pal["colors"]):
        pyxel.colors[i] = rgb
    return pal
