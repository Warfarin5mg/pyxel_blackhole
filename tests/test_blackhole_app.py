"""BlackHoleApp のヘッドレス結合テストおよび .pyxapp 整合性テスト"""

from pathlib import Path
import sys
import zipfile

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pyxel
from blackhole import (
    CAM_MAX_PITCH,
    DEFAULT_DIST,
    DEFAULT_PITCH,
    DEFAULT_ROLL,
    DEFAULT_YAW,
    FPS,
    KEY_PITCH_SPEED,
    KEY_ROLL_SPEED,
    BlackHoleApp,
)


@pytest.fixture(scope="module")
def app() -> BlackHoleApp:
    """pyxel.init は 1 プロセス 1 回限りのためモジュール単位で使い回す"""
    return BlackHoleApp(headless=True)


@pytest.fixture(autouse=True)
def _reset_scene(app: BlackHoleApp) -> None:
    app.scene.set_palette(0)
    app.scene.reset_camera()
    app.scene.auto_orbit = True


def test_initial_state(app: BlackHoleApp) -> None:
    assert app.scene.pal_idx == 0
    assert app.scene.pal["name"] == "GARGANTUA"
    assert app.scene.yaw == DEFAULT_YAW
    assert app.scene.pitch == DEFAULT_PITCH
    assert app.scene.roll == DEFAULT_ROLL
    assert app.scene.distance == DEFAULT_DIST


def test_palette_switching_and_draw(app: BlackHoleApp) -> None:
    for idx in range(3):
        app.scene.set_palette(idx)
        app.update()
        app.draw()
        assert app.scene.pal_idx == idx


def test_pitch_keys_and_clamp(app: BlackHoleApp, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pyxel, "btn", lambda k: k == pyxel.KEY_PAGEUP)
    app.update()
    assert app.scene.pitch == pytest.approx(DEFAULT_PITCH + KEY_PITCH_SPEED / FPS)

    for _ in range(120):
        app.update()
    assert app.scene.pitch == CAM_MAX_PITCH

    monkeypatch.setattr(pyxel, "btn", lambda k: k == pyxel.KEY_PAGEDOWN)
    for _ in range(240):
        app.update()
    assert app.scene.pitch == -CAM_MAX_PITCH


def test_roll_keys_no_quit_on_q_and_lens_basis(
    app: BlackHoleApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    quit_called = False

    def fake_quit() -> None:
        nonlocal quit_called
        quit_called = True

    monkeypatch.setattr(pyxel, "quit", fake_quit)
    monkeypatch.setattr(pyxel, "btn", lambda k: k == pyxel.KEY_Q)
    app.update()
    assert not quit_called
    assert app.scene.roll == pytest.approx((360.0 - KEY_ROLL_SPEED / FPS) % 360.0)

    monkeypatch.setattr(pyxel, "btn", lambda k: k == pyxel.KEY_E)
    app.update()
    assert app.scene.roll == pytest.approx(0.0, abs=1e-6)

    # ロール 90° でもレンズアーチ基準は水平を保ち、カメラ基底は直交単位ベクトルであること
    app.scene.roll = 90.0
    app.scene._update_camera()
    app.scene._rebuild_disk_meshes()
    app.draw()
    assert abs(app.scene.lens_right.y) < 1e-6
    assert abs(app.scene.cam_right.length() - 1.0) < 1e-5
    assert abs(app.scene.cam_up.length() - 1.0) < 1e-5
    assert abs(app.scene.cam_right.dot(app.scene.cam_up)) < 1e-5


def test_reset_camera(app: BlackHoleApp) -> None:
    app.scene.yaw = 123.0
    app.scene.pitch = 35.0
    app.scene.roll = 45.0
    app.scene.distance = 90.0
    app.scene.reset_camera()
    assert app.scene.yaw == DEFAULT_YAW
    assert app.scene.pitch == DEFAULT_PITCH
    assert app.scene.roll == DEFAULT_ROLL
    assert app.scene.distance == DEFAULT_DIST


def test_pyxapp_matches_source() -> None:
    pyxapp_path = ROOT_DIR / "blackhole.pyxapp"
    assert pyxapp_path.is_file()
    with zipfile.ZipFile(pyxapp_path) as zf:
        assert set(zf.namelist()) == {
            "blackhole/.pyxapp_startup_script",
            "blackhole/blackhole.py",
            "blackhole/palettes.py",
        }
        assert zf.read("blackhole/blackhole.py").decode("utf-8") == (
            ROOT_DIR / "blackhole.py"
        ).read_text(encoding="utf-8")
        assert zf.read("blackhole/palettes.py").decode("utf-8") == (
            ROOT_DIR / "palettes.py"
        ).read_text(encoding="utf-8")
