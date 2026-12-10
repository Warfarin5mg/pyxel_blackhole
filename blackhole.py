"""
ブラックホール疑似3Dビジュアライザー（pyxel.cube）

Pyxel 3.0 の 3D API（pyxel.cube）を用い、現代的なブラックホールの姿を
リアルタイム3D＋疑似重力レンズ変形メッシュ＋摩擦発光粒子シミュレーションで可視化します。

主な要素:
  - 事象の地平面（ブラックホール・シャドウ）と極細2重フォトンリング（白系統一）
  - 重力レンズでブラックホールの裏側が上下2重アーチ（一次像・二次像）へ湾曲する降着円盤
  - ケプラー差動回転と粘性摩擦により高温発光しながら渦巻き落下する3D粒子群
  - 点質量重力レンズで歪み迂回する全天星空（1×1 / 2×2 混在）と天の川・微かな星雲点描
  - 3つのカラーパレット切替（Pyxel標準 / Geminiオススメ / ガルガンチュア）

操作方法:
  - マウス左ドラッグ    : カメラを360度自由に回転（仰角・水平角）
  - マウスホイール / ↑↓ : ズームイン・ズームアウト
  - ← / →              : カメラ水平回転
  - PageUp / PageDown   : カメラ仰角（ピッチ）操作
  - Q / E               : カメラロール回転（傾き）
  - 1 / 2 / 3（または P）: パレット切替（Pyxel標準 / Geminiオススメ / ガルガンチュア）
  - T                   : 摩擦発光粒子の表示 ON/OFF
  - N                   : 天の川・微かな星雲の表示 ON/OFF
  - O                   : カメラ自動公転 ON/OFF
  - R                   : 視点を初期アングルへリセット
  - H                   : HUD 表示 ON/OFF（鑑賞用クリーンモード）
  - ESC                 : 終了
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass

import pyxel
from pyxel.cube import Camera, Mat4, Node, Primitive, Vec3

from palettes import PALETTES, apply_palette

# =============================================================================
# 画面・物理・ジオメトリ定数（お好みで調整可能）
#   ※ 実ウィンドウサイズは (SCREEN_W * DISPLAY_SCALE) × (SCREEN_H * DISPLAY_SCALE)
#      現在の 384×216 (16:9) × 3倍 = 1152×648 px。
#      フルHD以上の画面でさらに大きくしたい場合は DISPLAY_SCALE = 4 (1536×864) に変更可。
# =============================================================================
SCREEN_W = 384
SCREEN_H = 216
DISPLAY_SCALE = 3
FPS = 30

# ブラックホール各半径（ワールド座標単位）
R_SHADOW = 20.5          # 事象の地平面（ブラックホール・シャドウ）見かけ半径
R_PHOTON_INNER = 18.0    # シャドウ内側の極細サブリング（控えめな白系）
R_PHOTON_OUTER = 20.5    # シャドウ外縁の臨界フォトンリング（シャドウ輪郭にピタッと密着）
R_DISK_IN = 22.0         # 降着円盤の内縁（ISCO: 最内安定円軌道相当）
R_DISK_OUT = 78.0        # 降着円盤の外縁

# 降着円盤メッシュの分割数（粗くしても滑らかさを保つ最適バランス）
DISK_SEGS_U = 44         # 円周方向分割数
DISK_SEGS_V = 10         # 半径方向分割数
ARCH_SEGS_U = 28         # 裏側アーチ（半円）の円周方向分割数
ARCH_SEGS_V = 8          # 裏側アーチの半径方向分割数

# 引き寄せられて摩擦発光しながら落下する粒子数 & 背景の星空設定
NUM_PARTICLES = 220
NUM_STARS = 2200         # 全天の星空（1×1 / 2×2 混在）
NUM_MW_STARS = 4400      # 天の川の帯に集中配置する微光星屑数
NUM_NEBULA_PUFFS = 960   # 天の川沿いの微かな星雲ダスト塊数
STAR_LENS_SCALE = 1.2    # 星空重力レンズのアインシュタイン半径倍率（大きいほど外側まで歪む）

# 降着円盤テクスチャ解像度
TEX_W = 128
TEX_H = 64

# 初期カメラ・操作制限（水平近くから見据える象徴的なガルガンチュア構図）
DEFAULT_YAW = 0.0
DEFAULT_PITCH = 4.0
DEFAULT_ROLL = 0.0
DEFAULT_DIST = 180.0
CAM_MIN_DIST = 58.0
CAM_MAX_DIST = 300.0
CAM_MAX_PITCH = 60.0

# 速度パラメータ（すべて秒あたり基準に正規化済み：FPS を変えても見た目の速度は一定）
SIM_SPEED = 1.0          # シミュレーション全体速度倍率（1.0 = 標準、0.5 = 半速、2.0 = 倍速）
DISK_SPIN_BASE = 0.028   # 降着円盤テクスチャの基準回転速度係数 [周/秒 基準]
PARTICLE_OMEGA_BASE = 0.108   # 粒子の基準公転角速度 [rad/秒]
PARTICLE_INFALL_MIN = 0.27    # 粒子の落下速度・下限 [ワールド単位/秒]
PARTICLE_INFALL_MAX = 0.81    # 粒子の落下速度・上限 [ワールド単位/秒]
PARTICLE_FLICKER_FREQ = 0.9   # 粒子の輝度ゆらぎ角周波数 [rad/秒]

# カメラ移動速度（実時間ベース：SIM_SPEED の影響を受けない）
AUTO_ORBIT_SPEED = 3.6   # カメラ自動公転の角速度 [度/秒]（約100秒で1周）
KEY_ROTATE_SPEED = 84.0  # キーボード左右回転の角速度 [度/秒]
KEY_PITCH_SPEED = 24.0   # キーボード仰角（ピッチ）回転の角速度 [度/秒]
KEY_ROLL_SPEED = 24.0    # キーボードロール回転の角速度 [度/秒]
KEY_ZOOM_SPEED = 96.0    # キーボード上下ズーム速度 [ワールド単位/秒]


# =============================================================================
# 摩擦発光する降着ガス粒子
# =============================================================================
@dataclass
class AccretionParticle:
    r: float             # 中心からの軌道半径
    angle: float         # 方位角（ラジアン）
    y_off: float         # 円盤の厚み方向の揺らぎ
    omega_mul: float     # 固有の角速度係数
    infall_rate: float   # 摩擦による内側への落下速度
    phase: float         # 輝度ゆらぎ位相


# =============================================================================
# 降着円盤の渦巻き発光テクスチャ生成（全パレット共通輝度計算で一括生成）
# =============================================================================
def build_all_disk_textures(palettes: list[dict]) -> list[tuple[pyxel.Image, pyxel.Image]]:
    """全パレット分の降着円盤テクスチャ（水平円盤用・上下レンズアーチ用）を1パスで一括生成する。

    u(0..TEX_W-1): 円周角度、v(0..TEX_H-1): 半径方向（0=内縁高温、TEX_H-1=外縁低温）。
    色0は colkey=0（透過）として使い、ディザ模様で外縁を宇宙の闇へ溶け込ませる。
    """
    pal_targets: list[tuple[pyxel.Image, pyxel.Image, list[int], list[int], int, int]] = []
    for pal in palettes:
        tex_flat = pyxel.Image(TEX_W, TEX_H)
        tex_arch = pyxel.Image(TEX_W, TEX_H)
        tex_flat.cls(0)
        tex_arch.cls(0)
        ramp = pal["disk_ramp"]
        cool = pal["cool_ramp"]
        pal_targets.append((tex_flat, tex_arch, ramp, cool, len(ramp) - 1, len(cool) - 1))

    # 4×4 Bayer ディザ行列（低色数でも滑らかな光のグラデーションを実現）
    bayer = (
        (0, 8, 2, 10),
        (12, 4, 14, 6),
        (3, 11, 1, 9),
        (15, 7, 13, 5),
    )

    sin = math.sin
    cos = math.cos
    tau = math.tau
    ang_table = [(x / TEX_W) * tau for x in range(TEX_W)]
    doppler_table = [1.0 + 0.16 * sin(a) for a in ang_table]

    for y in range(TEX_H):
        v = y / (TEX_H - 1)  # 0.0(内縁) -> 1.0(外縁)
        radial_base = (1.0 - v) ** 1.15
        inner_soft = 1.0 if v >= 0.08 else v / 0.08
        bands = 0.55 + 0.25 * sin(v * 22.0 + 0.6) + 0.20 * sin(v * 47.0 + 1.8)
        flat_y_coeff = radial_base * inner_soft * (0.42 + 0.58 * bands)

        arch_radial = ((1.0 - v) ** 0.72) * (1.0 if v >= 0.04 else v / 0.04)
        arch_band = 0.68 + 0.20 * sin(v * 16.0 + 0.4) + 0.12 * cos(v * 32.0)
        arch_y_coeff = arch_radial * arch_band
        bayer_row = bayer[y & 3]
        v15 = v * 15.0
        v26 = v * 26.0
        v38 = v * 38.0
        is_inner_arch = v < 0.38

        for x in range(TEX_W):
            ang = ang_table[x]
            # ケプラー差動回転で引き伸ばされた螺旋フィラメント模様
            spiral = (
                0.50
                + 0.26 * sin(ang * 2.0 + v15)
                + 0.16 * sin(ang * 5.0 - v26 + 1.1)
                + 0.08 * cos(ang * 9.0 + v38)
            )

            # 水平円盤の輝度（内縁が鋭く光り、中〜外縁は繊細なフィラメントがうねる）
            inten_flat = flat_y_coeff * (0.58 + 0.48 * spiral) * doppler_table[x]
            if inten_flat < 0.0:
                inten_flat = 0.0
            elif inten_flat > 1.0:
                inten_flat = 1.0

            # レンズアーチ用は滑らかな白熱グラデーションの光輪に
            inten_arch = arch_y_coeff * (0.84 + 0.24 * spiral)
            if inten_arch < 0.0:
                inten_arch = 0.0
            elif inten_arch > 1.0:
                inten_arch = 1.0

            dith = (bayer_row[x & 3] + 0.5) / 16.0 - 0.5
            dith_r = dith * 0.85
            use_cool = inten_arch > 0.76 and is_inner_arch
            cool_norm = (0.65 + 0.35 * ((inten_arch - 0.76) / 0.24)) if use_cool else 0.0
            dith_c = dith * 0.5

            for tex_flat, tex_arch, ramp, cool, r_max, c_max in pal_targets:
                # 1) 水平円盤ピクセル決定
                if inten_flat > 0.045:
                    val = inten_flat * r_max + dith_r
                    idx = 0 if val < 0.0 else (r_max if val > r_max else int(val))
                    tex_flat.pset(x, y, ramp[idx])

                # 2) 重力レンズアーチピクセル決定（ノイズ感を出さず滑らかな光の帯＋内縁に白熱ハイライト）
                if inten_arch > 0.05:
                    if use_cool:
                        val = cool_norm * c_max + dith_c
                        cidx = 1 if val < 1.0 else (c_max if val > c_max else int(val))
                        tex_arch.pset(x, y, cool[cidx])
                    else:
                        val = inten_arch * r_max + dith_r
                        idx = 0 if val < 0.0 else (r_max if val > r_max else int(val))
                        tex_arch.pset(x, y, ramp[idx])

    return [(t[0], t[1]) for t in pal_targets]


# =============================================================================
# メイン3Dシーン（pyxel.cube.Node 継承）
# =============================================================================
class BlackHoleScene(Node):
    """疑似重力レンズ＋降着円盤＋摩擦発光粒子＋歪む星空を描画する3Dシーン"""

    def __init__(self) -> None:
        super().__init__()

        self.pal_idx = 2  # 初回はガルガンチュアから表示（1/2/3 で即切替）
        self.pal = apply_palette(self.pal_idx)

        self.camera = Camera()
        # 背景の歪む星空(1x1/2x2)を2D描画してから3Dシーンを重ねるためクリアはアプリ側で行う
        self.camera.clear_color = None
        self.camera.fov = 46.0
        self.camera.near = 2.0
        self.camera.far = 900.0

        # カメラ状態（マウスドラッグ＆ズーム操作）
        self.yaw = DEFAULT_YAW
        self.pitch = DEFAULT_PITCH
        self.roll = DEFAULT_ROLL
        self.distance = DEFAULT_DIST
        self.auto_orbit = True
        self.show_particles = True
        self.show_nebula = True
        self.show_hud = True

        self.dragging = False
        self.prev_mouse = (0, 0)

        # カメラ基底ベクトルキャッシュ（cam_* はロール適用後、lens_* は円盤基準のロール前基底）
        self.cam_eye = Vec3(0, 0, self.distance)
        self.cam_fwd = Vec3(0, 0, -1)
        self.cam_right = Vec3(1, 0, 0)
        self.cam_up = Vec3(0, 1, 0)
        self.lens_right = Vec3(1, 0, 0)
        self.lens_up = Vec3(0, 1, 0)
        self._update_camera()

        # 3パレット分の降着円盤テクスチャを一括事前生成（切替ラグ 0ms）
        self.textures_by_pal: list[tuple[pyxel.Image, pyxel.Image]] = build_all_disk_textures(PALETTES)

        # 降着円盤・上下重力レンズアーチのメッシュと事前計算テーブルを構築
        self._init_disk_geometry()

        # 摩擦発光しながら落下する3D粒子群を初期化
        self.particles: list[AccretionParticle] = [
            self._make_particle(random_radius=True, seed=i) for i in range(NUM_PARTICLES)
        ]

        # 遠景の天の川・微かな星雲・全天星空を構築
        self._build_skyfield()

        # 星空投影用の定数キャッシュ（焦点距離・画面四隅の最大観測角）
        self._sky_cx = SCREEN_W * 0.5
        self._sky_cy = SCREEN_H * 0.5
        self._sky_focal = self._sky_cy / math.tan(math.radians(self.camera.fov * 0.5))
        self._sky_max_obs_ang = math.atan2(
            math.hypot(self._sky_cx + 9.0, self._sky_cy + 9.0),
            self._sky_focal,
        )

        self.sim_time = 0.0

    # =========================================================================
    # ジオメトリ・星空・粒子ファクトリ
    # =========================================================================
    def _init_disk_geometry(self) -> None:
        """水平降着円盤（静的頂点）と上下重力レンズアーチ（動的頂点）および参照テーブルを構築"""
        self.disk_prim = self._create_grid_primitive(DISK_SEGS_U, DISK_SEGS_V)
        self.upper_arch_prim = self._create_grid_primitive(ARCH_SEGS_U, ARCH_SEGS_V)
        self.lower_arch_prim = self._create_grid_primitive(ARCH_SEGS_U, ARCH_SEGS_V)

        # 水平降着円盤の3D座標は不変なので初期化時に1回だけ埋める（毎フレームは u 座標のみ更新）
        pos_flat = self.disk_prim.positions
        idx_p = 0
        self._disk_u_vals = [iu / DISK_SEGS_U for iu in range(DISK_SEGS_U + 1)]
        self._disk_v_spin = [
            DISK_SPIN_BASE / ((0.35 + (iv / DISK_SEGS_V)) ** 1.35)
            for iv in range(DISK_SEGS_V + 1)
        ]
        cos_u = [math.cos(u * math.tau) for u in self._disk_u_vals]
        sin_u = [math.sin(u * math.tau) for u in self._disk_u_vals]
        for iv in range(DISK_SEGS_V + 1):
            r = R_DISK_IN + (iv / DISK_SEGS_V) * (R_DISK_OUT - R_DISK_IN)
            for iu in range(DISK_SEGS_U + 1):
                pos_flat[idx_p] = r * cos_u[iu]
                pos_flat[idx_p + 1] = 0.0
                pos_flat[idx_p + 2] = r * sin_u[iu]
                idx_p += 3

        # 上下レンズアーチの半径方向テーブル（毎フレームのべき乗計算を排除）
        self._arch_rings: list[tuple[float, float, float, float]] = []
        for iv in range(ARCH_SEGS_V + 1):
            v = iv / ARCH_SEGS_V
            r = R_DISK_IN + v * (R_DISK_OUT - R_DISK_IN)
            spin_rate = DISK_SPIN_BASE / ((0.35 + v) ** 1.35)
            arch_r_pri = R_SHADOW - 0.3 + (v ** 0.76) * 22.2
            arch_r_sec = R_SHADOW - 0.3 + (v ** 0.75) * 18.0
            self._arch_rings.append((r, spin_rate, arch_r_pri, arch_r_sec))

    def _build_skyfield(self) -> None:
        """天の川（星雲ダスト点描＋微光星屑）と全天星空（1×1 / 2×2 混在）を構築"""
        # 初期視点の背後を左斜め下〜右斜め上へ横切る銀河面基底
        mw_normal = Vec3(-0.46, 0.86, 0.21).normalize()
        mw_u = Vec3(0.0, 1.0, 0.0).cross(mw_normal).normalize()
        mw_v = mw_normal.cross(mw_u).normalize()

        # 1) 天の川沿いの微かな星雲ダスト塊 (方向Vec3, 色段階0..2, 散りパターンID)
        self.nebula_puffs: list[tuple[Vec3, int, int]] = []
        while len(self.nebula_puffs) < NUM_NEBULA_PUFFS:
            lon = pyxel.rndf(0.0, math.tau)
            lat = (pyxel.rndf(-1.0, 1.0) + pyxel.rndf(-1.0, 1.0)) * 0.115
            clump = 0.50 + 0.35 * math.sin(lon * 2.0 + 0.4) + 0.15 * math.sin(lon * 4.0 + 1.8)
            if pyxel.rndf(0.0, 1.0) > clump:
                continue
            c_lat = math.cos(lat)
            d = (
                mw_u * (c_lat * math.cos(lon))
                + mw_v * (c_lat * math.sin(lon))
                + mw_normal * math.sin(lat)
            ).normalize()
            col_tier = 2 if (abs(lat) < 0.055 and pyxel.rndf(0.0, 1.0) < 0.28) else (1 if pyxel.rndf(0.0, 1.0) < 0.6 else 0)
            self.nebula_puffs.append((d, col_tier, pyxel.rndi(0, 7)))

        # 星雲1塊あたりの点描オフセットパターン（接線方向t, 放射方向r）
        self._nebula_patterns: tuple[tuple[tuple[float, float], ...], ...] = (
            ((-1.5, -0.5), (0.5, 0.5), (1.8, -0.8), (-0.4, 1.6)),
            ((-2.0, 0.4), (0.0, -0.7), (1.4, 0.9), (2.4, -0.2)),
            ((-1.2, -1.2), (0.8, -0.3), (-0.3, 0.9), (1.9, 1.1)),
            ((-2.2, -0.4), (-0.5, 0.6), (1.0, -1.0), (2.0, 0.5)),
            ((-1.0, 1.2), (0.6, 0.0), (2.1, -0.7), (-1.8, -0.8)),
            ((-1.6, 0.2), (0.2, -1.3), (1.5, 0.3), (-0.2, 1.5)),
            ((-2.4, 0.8), (-0.6, -0.5), (0.9, 1.2), (2.2, -0.6)),
            ((-1.3, -0.9), (0.4, 0.7), (1.7, 0.1), (-0.8, 1.3)),
        )

        # 2) 天の川に沿った微光星屑 (方向Vec3, 明るさ段階0..2, サイズ1)
        self.mw_stars: list[tuple[Vec3, int, int]] = []
        while len(self.mw_stars) < NUM_MW_STARS:
            lon = pyxel.rndf(0.0, math.tau)
            lat = (pyxel.rndf(-1.0, 1.0) + pyxel.rndf(-1.0, 1.0)) * 0.14
            clump = 0.55 + 0.30 * math.sin(lon * 2.0 + 0.7) + 0.15 * math.cos(lon * 5.0 - 1.1)
            dark_lane = abs(lat - 0.02 * math.sin(lon * 3.0)) < 0.018
            if dark_lane and pyxel.rndf(0.0, 1.0) < 0.55:
                continue
            if pyxel.rndf(0.0, 1.0) > clump:
                continue
            c_lat = math.cos(lat)
            d = (
                mw_u * (c_lat * math.cos(lon))
                + mw_v * (c_lat * math.sin(lon))
                + mw_normal * math.sin(lat)
            ).normalize()
            r_t = pyxel.rndf(0.0, 1.0)
            mw_tier = 2 if r_t < 0.12 else (1 if r_t < 0.45 else 0)
            self.mw_stars.append((d, mw_tier, 1))

        # 3) 全天の星空 (方向Vec3, 明るさ段階0..4, サイズ1 or 2)
        self.stars: list[tuple[Vec3, int, int]] = []
        for i in range(NUM_STARS):
            # フィボナッチ球面＋擬似ジッターで全天に自然な星空を分布
            z = 1.0 - 2.0 * ((i + 0.5) / NUM_STARS)
            r_xy = math.sqrt(max(0.0, 1.0 - z * z))
            phi = i * 2.399963229728653 + pyxel.rndf(-0.08, 0.08)
            d = Vec3(r_xy * math.cos(phi), z, r_xy * math.sin(phi)).normalize()

            # 暗い星を多めにし、約16%を 2x2 ドットの少し大きな星としてランダム混在
            r_tier = pyxel.rndf(0.0, 1.0)
            if r_tier < 0.04:
                tier = 4
            elif r_tier < 0.14:
                tier = 3
            elif r_tier < 0.34:
                tier = 2
            elif r_tier < 0.64:
                tier = 1
            else:
                tier = 0
            size = 2 if pyxel.rndf(0.0, 1.0) < 0.16 else 1
            self.stars.append((d, tier, size))
    @staticmethod
    def _create_grid_primitive(segs_u: int, segs_v: int) -> Primitive:
        """(segs_u+1)×(segs_v+1) グリッドの三角形メッシュ Primitive を構築"""
        verts = (segs_u + 1) * (segs_v + 1)
        positions = [0.0] * (verts * 3)
        uvs: list[float] = []
        indices: list[int] = []

        for iv in range(segs_v + 1):
            v = iv / segs_v
            for iu in range(segs_u + 1):
                u = iu / segs_u
                uvs.extend((u, v))

        stride = segs_u + 1
        for iv in range(segs_v):
            for iu in range(segs_u):
                a = iv * stride + iu
                b = a + 1
                c = (iv + 1) * stride + iu
                d = c + 1
                indices.extend((a, b, c, b, d, c))

        return Primitive(
            Primitive.MODE_TRIANGLES,
            positions,
            indices,
            uvs=uvs,
            cull=Primitive.CULL_NONE,
        )

    @staticmethod
    def _make_particle(random_radius: bool = False, seed: int = 0) -> AccretionParticle:
        if random_radius:
            # 内側ほど密度が高くなる分布
            t = pyxel.rndf(0.0, 1.0) ** 1.25
            r = R_DISK_IN + t * (R_DISK_OUT - R_DISK_IN)
        else:
            r = pyxel.rndf(R_DISK_OUT * 0.78, R_DISK_OUT * 1.08)
        return AccretionParticle(
            r=r,
            angle=pyxel.rndf(0.0, math.tau),
            y_off=pyxel.rndf(-1.8, 1.8),
            omega_mul=pyxel.rndf(0.88, 1.15),
            infall_rate=pyxel.rndf(PARTICLE_INFALL_MIN, PARTICLE_INFALL_MAX),
            phase=seed * 0.73 + pyxel.rndf(0.0, math.tau),
        )

    # =========================================================================
    # パレット＆カメラ制御
    # =========================================================================
    def set_palette(self, idx: int) -> None:
        self.pal_idx = idx % len(PALETTES)
        self.pal = apply_palette(self.pal_idx)

    def _update_camera(self) -> None:
        rad_y = math.radians(self.yaw)
        rad_p = math.radians(self.pitch)
        eye = Vec3(
            self.distance * math.sin(rad_y) * math.cos(rad_p),
            self.distance * math.sin(rad_p),
            self.distance * math.cos(rad_y) * math.cos(rad_p),
        )
        target = Vec3.ZERO

        self.cam_eye = eye
        self.cam_fwd = (target - eye).normalize()
        world_up = Vec3(0.0, 1.0, 0.0)
        right = self.cam_fwd.cross(world_up)
        if right.length() < 1e-5:
            right = Vec3(1.0, 0.0, 0.0)
        else:
            right = right.normalize()
        up = right.cross(self.cam_fwd).normalize()

        # 重力レンズアーチ変形は降着円盤基準（ロール非依存）の基底で3D生成する
        self.lens_right = right
        self.lens_up = up

        if self.roll != 0.0:
            rad_r = math.radians(self.roll)
            cr = math.cos(rad_r)
            sr = math.sin(rad_r)
            right, up = right * cr + up * sr, up * cr - right * sr

        self.cam_right = right
        self.cam_up = up
        self.camera.transform = Mat4.look_at(eye, target, up)

    def reset_camera(self) -> None:
        self.yaw = DEFAULT_YAW
        self.pitch = DEFAULT_PITCH
        self.roll = DEFAULT_ROLL
        self.distance = DEFAULT_DIST
        self._update_camera()

    # =========================================================================
    # 疑似重力レンズ数理モデル（メッシュ頂点 & 粒子 共通）
    # =========================================================================
    def _disk_lens_point(self, r: float, phi: float, branch: int) -> Vec3:
        """裏側の降着円盤・粒子上の点 (r, phi) を疑似重力レンズで3D空間へマッピングする。

        branch:
          +1 : カメラの上側へめくれ上がる重力レンズアーチ（奥側半円）
          -1 : カメラの下側へ回り込む重力レンズアーチ（奥側半円）
        """
        raw_x = r * math.cos(phi)
        raw_z = r * math.sin(phi)

        # 降着円盤基準のカメラ座標系への射影成分（スカラー直計算で Vec3 生成を削減）
        rx, ry, rz = self.lens_right.x, self.lens_right.y, self.lens_right.z
        ux, uy, uz = self.lens_up.x, self.lens_up.y, self.lens_up.z
        fx_v, fy_v, fz_v = self.cam_fwd.x, self.cam_fwd.y, self.cam_fwd.z

        xc = raw_x * rx + raw_z * rz
        yc = raw_x * ux + raw_z * uz
        zc = raw_x * fx_v + raw_z * fz_v  # 正 = ブラックホールより奥側

        # 手前側はアーチ化せず元の位置に自然に繋ぐ
        back = zc / (r if r > 1e-4 else 1e-4)
        if back <= 1e-5:
            return Vec3(raw_x, 0.0, raw_z)

        sin_tilt = abs(fy_v)
        edge_factor = 1.0 - (sin_tilt ** 1.6)
        if edge_factor < 0.0:
            edge_factor = 0.0

        s = back * back * (3.0 - 2.0 * back)
        bend = s * edge_factor

        v = (r - R_DISK_IN) / (R_DISK_OUT - R_DISK_IN)
        if v < 0.0:
            v = 0.0
        elif v > 1.0:
            v = 1.0

        hemi = 1.0 if self.cam_eye.y >= 0.0 else -1.0
        if (branch * hemi) > 0:
            arch_r = R_SHADOW - 0.3 + (v ** 0.76) * 22.2
            x_squeeze = 0.80 + 0.20 * (1.0 - s)
        else:
            arch_r = R_SHADOW - 0.3 + (v ** 0.75) * 18.0
            x_squeeze = 0.74 + 0.26 * (1.0 - s)

        x_target = xc * x_squeeze
        if abs(x_target) < arch_r:
            y_lens = branch * math.sqrt(arch_r * arch_r - x_target * x_target)
        else:
            y_lens = yc

        fx = xc + (x_target - xc) * bend
        fy = yc + (y_lens - yc) * bend
        fz = zc * (1.0 - 0.55 * bend)
        if fz < 2.0:
            fz = 2.0

        return Vec3(
            rx * fx + ux * fy + fx_v * fz,
            ry * fx + uy * fy + fy_v * fz,
            rz * fx + uz * fy + fz_v * fz,
        )

    def _rebuild_disk_meshes(self) -> None:
        """毎フレーム、現在のカメラ姿勢と差動回転角から降着円盤 UV ＆上下アーチを更新"""
        # ---------------------------------------------------------------------
        # 1. 水平降着円盤：3D座標は不変のため UV の u 成分のみ高速更新
        # ---------------------------------------------------------------------
        uvs_flat = self.disk_prim.uvs
        u_vals = self._disk_u_vals
        sim_time = self.sim_time
        idx_u = 0
        for spin_rate in self._disk_v_spin:
            spin_u = sim_time * spin_rate
            for u in u_vals:
                uvs_flat[idx_u] = (u - spin_u) % 1.0
                idx_u += 2

        # ---------------------------------------------------------------------
        # 2. 上側（一次像）＆ 下側（二次像）の重力レンズアーチ（カメラ裏側の半円）
        #    高仰角でアーチが非表示（arch_alpha <= 0.05）のときは再構築をスキップ
        # ---------------------------------------------------------------------
        fx_v, fy_v, fz_v = self.cam_fwd.x, self.cam_fwd.y, self.cam_fwd.z
        sin_tilt = abs(fy_v)
        if sin_tilt >= 0.662:
            return

        edge_factor = 1.0 - (sin_tilt ** 1.6)
        if edge_factor < 0.0:
            edge_factor = 0.0

        rx, ry, rz = self.lens_right.x, self.lens_right.y, self.lens_right.z
        ux, uy, uz = self.lens_up.x, self.lens_up.y, self.lens_up.z
        north_hemi = self.cam_eye.y >= 0.0

        # カメラから見てちょうど「奥側」を向く方位角中心（±0.54πで継ぎ目ゼロ）
        back_center = math.atan2(fz_v, fx_v)
        half_span = math.pi * 0.54
        phi_step = (half_span * 2.0) / ARCH_SEGS_U
        phi_start = back_center - half_span
        inv_tau = 1.0 / math.tau

        # 円周方向の方位角・cos/sin・カメラ基底射影係数を1回だけ前計算し上下アーチで共有
        cos = math.cos
        sin = math.sin
        sqrt = math.sqrt
        arch_cols: list[tuple[float, float, float, float, float, float]] = []
        for iu in range(ARCH_SEGS_U + 1):
            phi = phi_start + iu * phi_step
            cp = cos(phi)
            sp = sin(phi)
            # 単位円周点 (cp, 0, sp) のカメラ座標射影（r を掛ける前の値）
            xc1 = cp * rx + sp * rz
            yc1 = cp * ux + sp * uz
            zc1 = cp * fx_v + sp * fz_v
            arch_cols.append((cp, sp, xc1, yc1, zc1, phi * inv_tau))

        pos_up = self.upper_arch_prim.positions
        uvs_up = self.upper_arch_prim.uvs
        pos_dn = self.lower_arch_prim.positions
        uvs_dn = self.lower_arch_prim.uvs

        ip = 0
        iu_ptr = 0
        for r, spin_rate, arch_r_pri, arch_r_sec in self._arch_rings:
            spin_u = sim_time * spin_rate
            if north_hemi:
                arch_r_up = arch_r_pri
                arch_r_dn = arch_r_sec
            else:
                arch_r_up = arch_r_sec
                arch_r_dn = arch_r_pri
            arch_r_up_sq = arch_r_up * arch_r_up
            arch_r_dn_sq = arch_r_dn * arch_r_dn

            for cp, sp, xc1, yc1, zc1, phi_u in arch_cols:
                u_tex = (phi_u - spin_u) % 1.0
                uvs_up[iu_ptr] = u_tex
                uvs_dn[iu_ptr] = u_tex
                iu_ptr += 2

                # 単位円周点の奥行き成分 zc1 は zc / r そのもの
                if zc1 <= 1e-5:
                    raw_x = r * cp
                    raw_z = r * sp
                    pos_up[ip] = raw_x
                    pos_up[ip + 1] = 0.0
                    pos_up[ip + 2] = raw_z
                    pos_dn[ip] = raw_x
                    pos_dn[ip + 1] = 0.0
                    pos_dn[ip + 2] = raw_z
                    ip += 3
                    continue

                xc = r * xc1
                yc = r * yc1
                zc = r * zc1
                s = zc1 * zc1 * (3.0 - 2.0 * zc1)
                bend = s * edge_factor
                one_minus_s = 1.0 - s
                sq_pri = 0.80 + 0.20 * one_minus_s
                sq_sec = 0.74 + 0.26 * one_minus_s
                if north_hemi:
                    x_sq_up, x_sq_dn = sq_pri, sq_sec
                else:
                    x_sq_up, x_sq_dn = sq_sec, sq_pri

                fz = zc * (1.0 - 0.55 * bend)
                if fz < 2.0:
                    fz = 2.0
                bx = fx_v * fz
                by = fy_v * fz
                bz = fz_v * fz

                # 上側アーチ (+1)
                xt_up = xc * x_sq_up
                if -arch_r_up < xt_up < arch_r_up:
                    yl_up = sqrt(arch_r_up_sq - xt_up * xt_up)
                else:
                    yl_up = yc
                fx_u = xc + (xt_up - xc) * bend
                fy_u = yc + (yl_up - yc) * bend
                pos_up[ip] = rx * fx_u + ux * fy_u + bx
                pos_up[ip + 1] = ry * fx_u + uy * fy_u + by
                pos_up[ip + 2] = rz * fx_u + uz * fy_u + bz

                # 下側アーチ (-1)
                xt_dn = xc * x_sq_dn
                if -arch_r_dn < xt_dn < arch_r_dn:
                    yl_dn = -sqrt(arch_r_dn_sq - xt_dn * xt_dn)
                else:
                    yl_dn = yc
                fx_d = xc + (xt_dn - xc) * bend
                fy_d = yc + (yl_dn - yc) * bend
                pos_dn[ip] = rx * fx_d + ux * fy_d + bx
                pos_dn[ip + 1] = ry * fx_d + uy * fy_d + by
                pos_dn[ip + 2] = rz * fx_d + uz * fy_d + bz

                ip += 3

    # =========================================================================
    # 更新ロジック（入力・粒子物理・メッシュ更新）
    # =========================================================================
    def on_update(self) -> None:
        # パレット切替（1 / 2 / 3 または P / SPACE）
        if pyxel.btnp(pyxel.KEY_1):
            self.set_palette(0)
        elif pyxel.btnp(pyxel.KEY_2):
            self.set_palette(1)
        elif pyxel.btnp(pyxel.KEY_3):
            self.set_palette(2)
        elif pyxel.btnp(pyxel.KEY_P) or pyxel.btnp(pyxel.KEY_SPACE):
            self.set_palette(self.pal_idx + 1)

        # 表示オプション切替（重力レンズは常時 ON 固定）
        if pyxel.btnp(pyxel.KEY_T):
            self.show_particles = not self.show_particles
        if pyxel.btnp(pyxel.KEY_N):
            self.show_nebula = not self.show_nebula
        if pyxel.btnp(pyxel.KEY_O):
            self.auto_orbit = not self.auto_orbit
        if pyxel.btnp(pyxel.KEY_H):
            self.show_hud = not self.show_hud
        if pyxel.btnp(pyxel.KEY_R):
            self.reset_camera()

        # 実時間デルタ（カメラ操作・自動公転用）とシミュレーション時間デルタ
        dt_real = 1.0 / FPS
        dt_sim = dt_real * SIM_SPEED

        # マウス左ドラッグによるカメラ回転
        mx, my = pyxel.mouse_x, pyxel.mouse_y
        if pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT):
            self.dragging = True
            self.prev_mouse = (mx, my)
        elif pyxel.btnr(pyxel.MOUSE_BUTTON_LEFT):
            self.dragging = False

        if self.dragging and pyxel.btn(pyxel.MOUSE_BUTTON_LEFT):
            dx = mx - self.prev_mouse[0]
            dy = my - self.prev_mouse[1]
            self.yaw = (self.yaw - dx * 0.55) % 360.0
            self.pitch = pyxel.clamp(self.pitch + dy * 0.48, -CAM_MAX_PITCH, CAM_MAX_PITCH)
            self.prev_mouse = (mx, my)
        elif self.auto_orbit:
            self.yaw = (self.yaw + AUTO_ORBIT_SPEED * dt_real) % 360.0

        # キーボード補助カメラ回転＆ズーム
        if pyxel.btn(pyxel.KEY_LEFT) or pyxel.btn(pyxel.KEY_A):
            self.yaw = (self.yaw - KEY_ROTATE_SPEED * dt_real) % 360.0
        if pyxel.btn(pyxel.KEY_RIGHT) or pyxel.btn(pyxel.KEY_D):
            self.yaw = (self.yaw + KEY_ROTATE_SPEED * dt_real) % 360.0
        if pyxel.btn(pyxel.KEY_UP) or pyxel.btn(pyxel.KEY_W):
            self.distance = pyxel.clamp(self.distance - KEY_ZOOM_SPEED * dt_real, CAM_MIN_DIST, CAM_MAX_DIST)
        if pyxel.btn(pyxel.KEY_DOWN) or pyxel.btn(pyxel.KEY_S):
            self.distance = pyxel.clamp(self.distance + KEY_ZOOM_SPEED * dt_real, CAM_MIN_DIST, CAM_MAX_DIST)
        if pyxel.btn(pyxel.KEY_PAGEUP):
            self.pitch = pyxel.clamp(self.pitch + KEY_PITCH_SPEED * dt_real, -CAM_MAX_PITCH, CAM_MAX_PITCH)
        if pyxel.btn(pyxel.KEY_PAGEDOWN):
            self.pitch = pyxel.clamp(self.pitch - KEY_PITCH_SPEED * dt_real, -CAM_MAX_PITCH, CAM_MAX_PITCH)
        if pyxel.btn(pyxel.KEY_Q):
            self.roll = (self.roll - KEY_ROLL_SPEED * dt_real) % 360.0
        if pyxel.btn(pyxel.KEY_E):
            self.roll = (self.roll + KEY_ROLL_SPEED * dt_real) % 360.0
        if pyxel.mouse_wheel != 0:
            self.distance = pyxel.clamp(self.distance - pyxel.mouse_wheel * 8.0, CAM_MIN_DIST, CAM_MAX_DIST)

        self._update_camera()
        self.sim_time += dt_sim

        # 摩擦で発光しながら吸い込まれる3D粒子の物理更新（秒あたり基準で FPS に非依存）
        for i, pt in enumerate(self.particles):
            # ケプラー角速度：中心に近いほど速く加速
            norm_r = max(0.08, (pt.r - R_SHADOW) / (R_DISK_OUT - R_SHADOW))
            omega = (PARTICLE_OMEGA_BASE / (norm_r ** 0.85)) * pt.omega_mul * dt_sim
            pt.angle = (pt.angle + omega) % math.tau
            # 粘性摩擦によるエネルギー損失 → 内側へスパイラル落下（内縁ほど急落下）
            pt.r -= pt.infall_rate * (1.0 + 1.3 / (norm_r + 0.25)) * dt_sim
            # 事象の地平面を越えたら吸い込まれて消滅し、外縁から新規粒子を補充
            if pt.r <= R_SHADOW + 0.6:
                self.particles[i] = self._make_particle(random_radius=False, seed=i)

        # 動的メッシュ更新
        self._rebuild_disk_meshes()

    def draw_background_stars(self) -> None:
        """重力レンズで歪む遠景の星空（天の川・微かな星雲点描・1x1/2x2星）を2D描画"""
        star_cols = self.pal["star_cols"]
        neb_cols = self.pal["nebula_cols"]
        max_tier = len(star_cols) - 1
        max_neb = len(neb_cols) - 1
        cx = self._sky_cx
        cy = self._sky_cy
        focal = self._sky_focal

        # ブラックホールの見かけ視半径・有効アインシュタイン半径と、厳密な視錐台カリング閾値
        shadow_ang = math.atan2(R_SHADOW, self.distance)
        theta_e = shadow_ang * STAR_LENS_SCALE
        theta_e_sq = theta_e * theta_e
        theta_e_sq_4 = 4.0 * theta_e_sq
        max_obs = self._sky_max_obs_ang
        beta_max = max_obs - theta_e_sq / max_obs
        min_dot_f = math.cos(beta_max) if beta_max > 0.05 else 0.9987
        if min_dot_f < 0.15:
            min_dot_f = 0.15

        fwd = self.cam_fwd
        right = self.cam_right
        up = self.cam_up
        hypot = math.hypot
        atan2 = math.atan2
        sqrt = math.sqrt
        tan = math.tan
        pset = pyxel.pset
        rect = pyxel.rect
        line = pyxel.line

        # 1) 天の川沿いの微かな星雲ダスト塊（NEBULA:OFF 時はループ自体をスキップ）
        if self.show_nebula:
            patterns = self._nebula_patterns
            for s_dir, tier, pat_id in self.nebula_puffs:
                dot_f = s_dir.dot(fwd)
                if dot_f <= min_dot_f:
                    continue
                sx = s_dir.dot(right)
                sy = s_dir.dot(up)
                ang_sin = hypot(sx, sy)
                if ang_sin < 1e-4:
                    continue
                beta = atan2(ang_sin, dot_f)
                theta_obs = 0.5 * (beta + sqrt(beta * beta + theta_e_sq_4))
                if theta_obs >= max_obs:
                    continue
                ux = sx / ang_sin
                uy = sy / ang_sin
                proj_r = tan(theta_obs) * focal
                px = cx + ux * proj_r
                py = cy - uy * proj_r
                if px < -8.0 or px >= SCREEN_W + 8.0 or py < -8.0 or py >= SCREEN_H + 8.0:
                    continue

                stretch = theta_obs / (beta if beta > 0.08 else 0.08)
                if stretch > 2.4:
                    stretch = 2.4
                col = neb_cols[tier if tier < max_neb else max_neb]
                tx = uy * stretch
                ty = ux * stretch
                rx = ux
                ry = -uy
                for dt, dr in patterns[pat_id]:
                    qx = round(px + tx * dt + rx * dr)
                    qy = round(py + ty * dt + ry * dr)
                    if 0 <= qx < SCREEN_W and 0 <= qy < SCREEN_H:
                        pset(qx, qy, col)

        # 2) 天の川星屑（ON時のみ）＋ 全天星空（1x1 / 2x2 ランダム混在＋近傍アーク化）
        star_lists = (self.mw_stars, self.stars) if self.show_nebula else (self.stars,)
        for star_list in star_lists:
            for s_dir, tier, size in star_list:
                dot_f = s_dir.dot(fwd)
                if dot_f <= min_dot_f:
                    continue
                sx = s_dir.dot(right)
                sy = s_dir.dot(up)
                ang_sin = hypot(sx, sy)
                if ang_sin < 1e-4:
                    continue

                # 点質量重力レンズの一次像解: θ = 0.5 * (β + sqrt(β^2 + 4 * θ_E^2))
                beta = atan2(ang_sin, dot_f)
                theta_obs = 0.5 * (beta + sqrt(beta * beta + theta_e_sq_4))
                if theta_obs >= max_obs:
                    continue

                ux = sx / ang_sin
                uy = sy / ang_sin
                proj_r = tan(theta_obs) * focal
                px = cx + ux * proj_r
                py = cy - uy * proj_r
                if px < -8.0 or px >= SCREEN_W + 8.0 or py < -8.0 or py >= SCREEN_H + 8.0:
                    continue

                stretch = theta_obs / (beta if beta > 0.06 else 0.06)
                col_idx = tier + (1 if stretch > 1.40 else 0)
                col = star_cols[col_idx if col_idx < max_tier else max_tier]

                if stretch > 1.60 and (size == 2 or tier >= 2):
                    half_len = (stretch - 1.35) * 0.85
                    if half_len > 2.2:
                        half_len = 2.2
                    dx_l = uy * half_len
                    dy_l = ux * half_len
                    line(round(px - dx_l), round(py - dy_l), round(px + dx_l), round(py + dy_l), col)
                elif size == 2:
                    rect(round(px), round(py), 2, 2, col)
                else:
                    pset(round(px), round(py), col)

    # =========================================================================
    # 3D 描画（レンズアーチ → 事象の地平面 → 水平円盤 → 粒子 → フォトンリング）
    # =========================================================================
    def on_draw(self) -> None:
        self.shaded(False)
        tex_flat, tex_arch = self.textures_by_pal[self.pal_idx]

        # 深度バッファを有効にして3D立体オブジェクトを描画（星空は draw_background_stars で描画済み）
        self.depth_test(True)
        self.depth_write(True)

        # 1. 重力レンズの上下アーチ（高仰角になるにつれ自然にフェードアウトし真上で継ぎ目ゼロ）
        sin_tilt = abs(self.cam_fwd.y)
        arch_alpha = pyxel.clamp((0.68 - sin_tilt) / 0.36, 0.0, 1.0)
        if arch_alpha > 0.05:
            self.dither(arch_alpha)
            self.prim(Mat4.IDENTITY, self.lower_arch_prim, tex_arch, colkey=0)
            self.prim(Mat4.IDENTITY, self.upper_arch_prim, tex_arch, colkey=0)
            self.dither(1.0)

        # 2. 事象の地平面（光を一切逃さない真っ黒な真円・深度書込みあり）
        self.circ(Vec3.ZERO, R_SHADOW, 0)

        # 3. 水平降着円盤（手前側がシャドウの前を横切り、裏側はシャドウに隠れる）
        self.prim(Mat4.IDENTITY, self.disk_prim, tex_flat, colkey=0)

        # 4. 摩擦発光しながら渦巻き落下する3D粒子群（軌跡線＋輝点）
        if self.show_particles:
            self._draw_particles()

        # 5. 事象の地平面の縁を囲む極細2重フォトンリング（カメラ正対の真円）
        self._draw_photon_rings()

    def _draw_particles(self) -> None:
        """引き寄せられて摩擦発光する3D粒子を、重力レンズ付きでプロットする"""
        hot_cols = self.pal["particle_hot"]
        h_max = len(hot_cols) - 1
        fwd_x, fwd_y, fwd_z = self.cam_fwd.x, self.cam_fwd.y, self.cam_fwd.z
        sin_tilt = abs(fwd_y)
        edge_factor = 1.0 - (sin_tilt ** 1.6)
        if edge_factor < 0.0:
            edge_factor = 0.0
        inv_disk_span = 1.0 / (R_DISK_OUT - R_DISK_IN)
        flicker_base = self.sim_time * PARTICLE_FLICKER_FREQ
        cos = math.cos
        sin = math.sin
        draw_line = self.line
        draw_pset = self.pset
        lens_pt = self._disk_lens_point

        for pt in self.particles:
            # 半径が小さいほど摩擦加熱が激しくなり、高温色（白〜黄）へ変化
            v = (pt.r - R_DISK_IN) * inv_disk_span
            if v < 0.0:
                v = 0.0
            elif v > 1.0:
                v = 1.0
            heat = (1.0 - v) ** 0.78
            flicker = 0.08 * sin(flicker_base + pt.phase)
            cval = (heat + flicker) * h_max
            cidx = 0 if cval < 0.0 else (h_max if cval > h_max else int(cval))
            col = hot_cols[cidx]

            d_ang = 0.045 + 0.085 * (1.0 - v)
            px = pt.r * cos(pt.angle)
            py = pt.y_off * (0.3 + v * 0.7)
            pz = pt.r * sin(pt.angle)

            # 手前側の粒子はそのままプロット、奥側の粒子は重力レンズで上・下アーチ上にもプロット
            zc = px * fwd_x + py * fwd_y + pz * fwd_z
            if zc <= 0.0 or edge_factor < 0.08:
                p_now = Vec3(px, py, pz)
                if heat > 0.35:
                    prev_r = pt.r + 0.25
                    prev_a = pt.angle - d_ang
                    p_prev = Vec3(prev_r * cos(prev_a), py, prev_r * sin(prev_a))
                    draw_line(p_prev, p_now, col)
                else:
                    draw_pset(p_now, col)
            else:
                # 裏側粒子：一次像（上アーチ）を駆け抜ける光点＋一部は二次像（下アーチ）へ
                p_up = lens_pt(pt.r, pt.angle, 1)
                if heat > 0.42:
                    p_up_prev = lens_pt(pt.r + 0.2, pt.angle - d_ang, 1)
                    draw_line(p_up_prev, p_up, col)
                else:
                    draw_pset(p_up, col)
                if (int(pt.phase * 10) % 2) == 0:
                    p_dn = lens_pt(pt.r, pt.angle, -1)
                    draw_pset(p_dn, col)

    def _draw_photon_rings(self) -> None:
        """事象の地平面の輪郭を鋭く縁取る極細2重フォトンリングを真円で描画"""
        # シャドウ円（原点平面）よりごくわずかにカメラ手前へ浮かせて Z ファイティングを防止
        # （手前の降着円盤より十分奥のため、深度テストで円盤の裏へ自然に隠れる）
        col_in = self.pal["photon_inner"]
        col_out = self.pal["photon_outer"]

        self.circb(self.cam_fwd * (-0.2), R_PHOTON_OUTER, col_out)
        self.circb(self.cam_fwd * (-0.3), R_PHOTON_INNER, col_in)


# =============================================================================
# アプリケーション本体
# =============================================================================
class BlackHoleApp:
    """ブラックホール・ビジュアライザーのメインアプリ"""

    def __init__(self, headless: bool = False) -> None:
        pyxel.init(
            SCREEN_W,
            SCREEN_H,
            title="BLACK HOLE 3D VISUALIZER (pyxel.cube)",
            fps=FPS,
            display_scale=DISPLAY_SCALE,
            quit_key=pyxel.KEY_ESCAPE,
            headless=headless,
        )
        pyxel.mouse(True)
        self.scene = BlackHoleScene()

        # 実測 FPS 計測用（直近フレーム間隔の移動平均）
        self._frame_times: deque[float] = deque(maxlen=15)
        self._last_draw_time = time.perf_counter()
        self.measured_fps = float(FPS)

    def update(self) -> None:
        self.scene.update()

    def _draw_text(self, x: int, y: int, text: str, col: int) -> None:
        pyxel.text(x + 1, y + 1, text, 0)
        pyxel.text(x, y, text, col)

    def _update_fps_counter(self) -> None:
        now = time.perf_counter()
        dt = now - self._last_draw_time
        self._last_draw_time = now
        if dt > 0.0:
            self._frame_times.append(dt)
            avg_dt = sum(self._frame_times) / len(self._frame_times)
            if avg_dt > 0.0:
                self.measured_fps = min(99.9, 1.0 / avg_dt)

    def draw(self) -> None:
        self._update_fps_counter()
        pyxel.cls(0)
        self.scene.draw_background_stars()
        self.scene.draw(0, 0, SCREEN_W, SCREEN_H)

        if not self.scene.show_hud:
            return

        pal = self.scene.pal
        acc = pal["ui_accent"]
        dim = pal["ui_dim"]

        # 左上：現在のパレットと状態表示（標準内蔵フォント・英語表記）
        self._draw_text(6, 5, f"[{pal['key_label']}] {pal['name']}", acc)
        pt_s = "ON" if self.scene.show_particles else "OFF"
        neb_s = "ON" if self.scene.show_nebula else "OFF"
        orbit_s = "ON" if self.scene.auto_orbit else "OFF"
        roll_disp = ((self.scene.roll + 180.0) % 360.0) - 180.0
        self._draw_text(
            6, 13,
            f"PARTICLES:{pt_s}  NEBULA:{neb_s}  ORBIT:{orbit_s}  PITCH:{self.scene.pitch:+.0f}  ROLL:{roll_disp:+.0f}",
            dim,
        )

        # 右上：実測 FPS 表示
        fps_str = f"FPS {self.measured_fps:4.1f}"
        self._draw_text(SCREEN_W - len(fps_str) * 4 - 6, 5, fps_str, acc)

        # 最下部：控えめな操作ガイド（384px 幅にスッキリ収める）
        guide = "DRAG:ROTATE WHEEL:ZOOM PGUP/DN:PITCH Q/E:ROLL 1-3:PAL T:PTCL N:NEBULA O:ORBIT R:RESET H:HUD"
        self._draw_text((SCREEN_W - len(guide) * 4) // 2, SCREEN_H - 9, guide, dim)

    def run(self) -> None:
        pyxel.run(self.update, self.draw)


def main() -> None:
    app = BlackHoleApp()
    app.run()


if __name__ == "__main__":
    main()
