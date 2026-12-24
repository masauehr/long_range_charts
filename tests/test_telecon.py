"""telecon.py（テレコネクション指数）のテスト。"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import telecon  # noqa: E402


def test_点の指数の重みの合計は0():
    for k, d in telecon.INDICES.items():
        if "pts" in d:
            assert abs(sum(p[2] for p in d["pts"])) < 1e-12, k


def test_全指数に部品と単位と季節の注記がある():
    for k, d in telecon.INDICES.items():
        assert telecon.components(d), k
        assert d["unit"] in ("gpm", "℃", "m/s", "hPa") and d["season"] and d["simple"] and d["var"] in telecon.VAR_SRC, k


def test_領域平均は欠測を除き経度の巻き込みも扱える():
    lat = np.arange(90, -90.1, -2.5)
    lon = np.arange(0, 360, 2.5)
    z = np.ones((len(lat), len(lon)))
    z[:, 40:60] = np.nan                                                           # 陸（欠測）の帯
    assert abs(telecon.box_mean(z, lat, lon, (-10, 10, 80, 120, 1.0)) - 1.0) < 1e-9     # 欠測の格子を除いて平均
    z2 = np.tile(lon, (len(lat), 1))
    v = telecon.box_mean(z2, lat, lon, (-10, 10, 350, 10, 1.0))                         # 経度が0°をまたぐ領域
    assert v.shape == () and 0 < v < 360


def test_流線関数から南北風を求める():
    lat = np.arange(90, -90.1, -2.5)
    lon = np.arange(0, 360, 2.5)
    a = 6.371e6
    psi = np.tile(np.sin(np.deg2rad(lon)), (len(lat), 1)) * np.cos(np.deg2rad(lat))[:, None]       # ψ = cosφ·sinλ（10⁶ m²/s）
    v = telecon.psi_to_v(psi, lat, lon)
    i, j = int(np.argmin(np.abs(lat - 40))), int(np.argmin(np.abs(lon - 90)))                      # λ=90° で ∂ψ/∂λ = cosφ·cosλ = 0
    assert abs(v[i, j]) < 1e-6
    j0 = int(np.argmin(np.abs(lon - 0)))                                                           # λ=0° で v = 1e6/a（m/s）
    assert abs(v[i, j0] - 1e6 / a) / (1e6 / a) < 0.01
    assert np.isnan(v[0]).all()                                                                    # 極は NaN


def test_PJは横浜が高く恒春が低いと正():
    lat = np.arange(90, -90.1, -2.5)
    lon = np.arange(0, 360, 2.5)
    p = np.zeros((len(lat), len(lon)))
    p[int(np.argmin(np.abs(lat - 35.4))), int(np.argmin(np.abs(lon - 139.6)))] = 3.0
    p[int(np.argmin(np.abs(lat - 22.0))), int(np.argmin(np.abs(lon - 120.7)))] = -2.0
    d = telecon.INDICES["PJ"]
    assert abs(telecon.combine(telecon.component_values(p, lat, lon, d), telecon.components(d)) - 5.0) < 1e-9


def test_AOは極が低いと正でDMIは西が暖かいと正():
    lat = np.arange(90, -90.1, -2.5)
    lon = np.arange(0, 360, 2.5)
    z = np.zeros((len(lat), len(lon)))
    z[lat >= 65] = -100.0                                                          # 極域の高度が低い
    ao = telecon.combine(telecon.component_values(z, lat, lon, telecon.INDICES["AO"]), telecon.components(telecon.INDICES["AO"]))
    assert abs(ao - 100.0) < 1e-6
    sst = np.zeros((len(lat), len(lon)))
    sst[np.ix_((lat >= -10) & (lat <= 10), (lon >= 50) & (lon <= 70))] = 1.0         # 西側が暖かい
    d = telecon.INDICES["IOD"]
    assert telecon.combine(telecon.component_values(sst, lat, lon, d), telecon.components(d)) > 0.9


def test_点の値は最寄りの格子で西経は東経に直す():
    lat = np.arange(90, -90.1, -2.5)
    lon = np.arange(0, 360, 2.5)
    z = np.tile(lon, (len(lat), 1)) + 1000 * np.tile(lat[:, None], (1, len(lon)))       # 値から格子の位置が分かる
    v = telecon.point_values(z, lat, lon, [(20, -160, 1.0)])
    assert v[0] == 200.0 + 1000 * 20.0


def test_指数は気候値の平均を引いた偏差の組み合わせ():
    rng = np.random.default_rng(0)
    clim_s = rng.normal(5500, 40, size=(300, 2))                                   # WP の2点
    pts = telecon.INDICES["WP"]["pts"]
    members = np.array([[5600.0, 5400.0], [5700.0, 5300.0]])                        # 点1が高く点2が低い → 正
    st = telecon.index_stats("WP", clim_s, members, np.zeros(300))
    assert st["fc"] > 100 and st["z"] > 0 and st["pct"] > 90 and len(st["members"]) == 2
