"""mjo_eof.py（RMM 型のパターン作成・当てはめ）と mjo_fcst.py（予測）の補助関数のテスト。"""
import datetime as dt
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mjo_eof as E  # noqa: E402
import mjo_fcst as F  # noqa: E402


def test_背景除去は定数なら0で_最初の120日はNaN():
    a = np.full((200, 3, 4), 5.0)
    out = E.remove_background(a, 120)
    assert np.isnan(out[:120]).all()
    assert np.allclose(out[120:], 0.0)


def test_背景除去は直前の日々の平均を引く():
    a = np.arange(10, dtype=float).reshape(10, 1, 1) * np.ones((1, 3, 2))
    out = E.remove_background(a, 4)
    assert np.isclose(out[5, 0, 0], 5 - np.mean([1, 2, 3, 4]))        # その日を含まない直前4日


def test_季節変化の当てはめは年周期を消す():
    days = [dt.date(2024, 1, 1) + dt.timedelta(days=i) for i in range(900)]
    t = np.array([(d - dt.date(2000, 1, 1)).days for d in days], dtype=float)
    x = (3.0 + 2.0 * np.cos(2 * np.pi * t / 365.25))[:, None, None] * np.ones((1, 3, 5))
    coef = E.fit_seasonal(days, x)
    assert np.abs(E.deseason(days, x, coef)).max() < 1e-6


def test_パターンの回帰と当てはめで_RMMを復元できる():
    rng = np.random.default_rng(1)
    pat = rng.normal(size=(2, 3 * 8))
    rmm = rng.normal(size=(300, 2))
    a = (rmm @ pat).reshape(300, 3, 8)
    pat2 = E.fit(a, rmm)
    assert np.allclose(pat2, pat, atol=1e-4)
    back = E.project(a, pat2)
    assert np.allclose(back, rmm, atol=1e-4)


def test_欠測のある日はNaNで返す():
    pat = np.eye(2, 6)
    a = np.zeros((3, 3, 2))
    a[1, 0, 0] = np.nan
    out = E.project(a, pat)
    assert np.isnan(out[1]).all() and np.isfinite(out[0]).all()


def test_過去の初期日は毎週の更新で使い回せる():
    ps = F.past_inits("20261224")
    ps2 = F.past_inits("20261231")                                    # 1週後の目標日
    assert len(set(ps) & set(ps2)) >= len(ps) - 6                     # 同じ7日おきの格子なので、大半は同じ日付（取得済みを再利用）
    assert all(p < dt.date(2026, 12, 24) for p in ps)
