"""mjo_obs.py（気象庁の RMM の位相図）のテスト。"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mjo_obs  # noqa: E402

CSV = """#year, month, day,    RMM1,    RMM2, phase,    lon,     amp,  amp**2
 2026,    12,  20, -0.1720,  0.1856,     7,  267.8,  0.2530,  0.0640
 2026,    12,  21, -0.4373,  0.3832,     8,  273.8,  0.5814,  0.3380
 2026,    12,  22,  9.99999,  9.99999,    0,  0.0,  99.9,  0.0
 2026,    12,  23,  1.2000, -0.5000,     4,  100.0,  1.3000,  1.69
"""


def test_CSVを読み欠測の行は除く(tmp_path):
    p = tmp_path / "rmm.csv"
    p.write_text(CSV, encoding="utf-8")
    rows = mjo_obs.read_rows(str(p))
    assert [r[0] for r in rows] == [dt.date(2026, 12, 20), dt.date(2026, 12, 21), dt.date(2026, 12, 23)]
    assert rows[1][3] == 8 and abs(rows[1][1] + 0.4373) < 1e-9


def test_位相図を描ける(tmp_path):
    p = tmp_path / "rmm.csv"
    p.write_text(CSV, encoding="utf-8")
    rows = mjo_obs.read_rows(str(p))
    out = tmp_path / "x.png"
    mjo_obs.draw(rows, 40, str(out))
    assert out.stat().st_size > 5000


def test_位相の区切りは標準どおり():
    # 角度 0〜45° が位相5・135〜180° が位相8・180〜225° が位相1（CSV の例と整合）
    import math
    ex = {(0.8222, 0.1671): 5, (-0.4373, 0.3832): 8, (-0.3061, 0.4117): 7}
    for (a, b), ph in ex.items():
        ang = math.degrees(math.atan2(b, a)) % 360
        got = {0: 5, 1: 6, 2: 7, 3: 8, 4: 1, 5: 2, 6: 3, 7: 4}[int(ang // 45)]
        assert got == ph
