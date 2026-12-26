"""MJO 指数（RMM 型）の空間パターンを作る。気象庁の RMM1・RMM2 に、観測の OLR・850hPa東西風・200hPa東西風を回帰する。

気象庁の EOF は図でしか公開されておらず数値が無い。NOAA PSL の観測（OLR・東西風）は 2026-12 に応答しないため、
AWS の CFS 解析（CDAS・fetch_cdas.py）の 2023-05〜 を使い、気象庁の RMM の時系列に合うパターンを回帰で求める
（Wheeler and Hendon 2004 の手順＝季節変化の除去・120日平均の除去・15°S–15°N 平均・各変数を全体の標準偏差で規格化、の考え方に沿う）。
- 前処理 `anomaly_series`: 季節変化（年平均＋3調和）を引く → 120日の過去平均を引く → 15°S–15°N 平均 → 各変数の標準偏差で割る
- パターン `fit`: 前処理後の 3変数×144経度 のベクトルを、RMM1・RMM2 に回帰（最小二乗）
- 位相図用の値 `project`: 前処理後のベクトルを、パターンに最小二乗で当てはめて RMM1・RMM2 を求める
保存: data/mjo_eof.npz  patterns[2, 432]・norm[3]（規格化の標準偏差）・clim（季節変化の係数）・lon
使い方: python mjo_eof.py            パターンを作り、期間を分けて検証（相関）を表示して保存
"""
import datetime as dt
import glob
import os

import numpy as np

import mjo_obs

HERE = os.path.dirname(os.path.abspath(__file__))
CDAS_DIR = os.path.join(HERE, "data", "cdas")
OUT = os.path.join(HERE, "data", "mjo_eof.npz")
VARS = ["olr", "u850", "u200"]
LAT = np.arange(90, -90.1, -2.5)              # fetch_cfs.LAT と同じ（北→南）
LAT_SEL = (LAT >= -15) & (LAT <= 15)
NH = 4                                        # 季節変化の調和数（年周期・半年・…を含む）。WH04 は年平均＋3調和
BG_DAYS = 120


def load_cdas():
    """data/cdas の日別ファイルを読み、日付の配列と [日, 3変数, 経度144]（15°S–15°N 平均）を返す。"""
    files = sorted(glob.glob(os.path.join(CDAS_DIR, "[0-9]" * 8 + ".npz")))
    days, rows = [], []
    for f in files:
        z = np.load(f)
        days.append(dt.datetime.strptime(os.path.basename(f)[:8], "%Y%m%d").date())
        rows.append(np.stack([np.nanmean(z[v][LAT_SEL], axis=0) for v in VARS]))
    return days, np.array(rows)


def harmonics(days):
    """季節変化の説明変数: 1, cos/sin(2πk·年内の日/365.25)（k=1..NH-1）。"""
    t = np.array([(d - dt.date(2000, 1, 1)).days for d in days], dtype=float)
    cols = [np.ones_like(t)]
    for k in range(1, NH):
        cols += [np.cos(2 * np.pi * k * t / 365.25), np.sin(2 * np.pi * k * t / 365.25)]
    return np.stack(cols, axis=1)


def fit_seasonal(days, x):
    """季節変化の係数 [説明変数, 3, 144]。"""
    H = harmonics(days)
    flat = x.reshape(len(days), -1)
    coef, *_ = np.linalg.lstsq(H, flat, rcond=None)
    return coef.reshape(H.shape[1], *x.shape[1:])


def deseason(days, x, coef):
    H = harmonics(days)
    return x - np.tensordot(H, coef, axes=(1, 0))


def remove_background(a, days=BG_DAYS):
    """各日から、その日を含まない直前 days 日の平均を引く（最初の days 日は NaN）。"""
    out = np.full_like(a, np.nan)
    c = np.cumsum(np.concatenate([np.zeros((1,) + a.shape[1:]), a]), axis=0)
    for i in range(days, len(a)):
        out[i] = a[i] - (c[i] - c[i - days]) / days
    return out


def normalize(a, norm=None):
    """変数ごとに、全経度・全日の標準偏差で割る（WH04 の規格化）。norm を渡すとそれを使う。"""
    if norm is None:
        norm = np.array([np.nanstd(a[:, v]) for v in range(a.shape[1])])
    return a / norm[None, :, None], norm


def fit(a, rmm, ridge=1e-6):
    """a: [日, 3, 144]（前処理後）、rmm: [日, 2]。a ≈ rmm @ patterns の最小二乗。patterns は [2, 432]。"""
    ok = np.isfinite(a).all(axis=(1, 2)) & np.isfinite(rmm).all(axis=1)
    X = a[ok].reshape(ok.sum(), -1)
    R = rmm[ok]
    return np.linalg.solve(R.T @ R + ridge * np.eye(2), R.T @ X)


def project(a, patterns):
    """a: [日, 3, 144] → [日, 2]。各日のベクトルをパターンへ最小二乗で当てはめた係数（RMM1・RMM2）。"""
    flat = a.reshape(len(a), -1)
    ok = np.isfinite(flat).all(axis=1)
    out = np.full((len(a), 2), np.nan)
    G = patterns @ patterns.T
    out[ok] = np.linalg.solve(G, patterns @ flat[ok].T).T
    return out


def prepare(days, x, coef=None, norm=None):
    """観測の日別値 → 前処理後（季節変化・120日平均を除去し規格化）。"""
    if coef is None:
        coef = fit_seasonal(days, x)
    a = remove_background(deseason(days, x, coef))
    a, norm = normalize(a, norm)
    return a, coef, norm


def corr(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


def main():
    days, x = load_cdas()
    rows = {r[0]: r for r in mjo_obs.read_rows(mjo_obs.CSV_PATH)}
    rmm = np.array([[rows[d][1], rows[d][2]] if d in rows else [np.nan, np.nan] for d in days])
    print(f"観測 {days[0]}〜{days[-1]}（{len(days)}日）・JMA RMM と重なる日 {int(np.isfinite(rmm[:, 0]).sum())}")
    a, coef, norm = prepare(days, x)
    # 検証: 前半で作り、後半（学習に使っていない期間）で RMM を再現できるか
    cut = len(days) * 2 // 3
    pat_h = fit(a[:cut], rmm[:cut])
    pr = project(a[cut:], pat_h)
    print(f"検証（前半{cut}日で作成→後半{len(days) - cut}日）: RMM1 相関 {corr(pr[:, 0], rmm[cut:, 0]):.3f}・RMM2 相関 {corr(pr[:, 1], rmm[cut:, 1]):.3f}"
          f"・振幅 相関 {corr(np.hypot(*pr.T), np.hypot(*rmm[cut:].T)):.3f}")
    pat = fit(a, rmm)
    pr = project(a, pat)
    print(f"全期間（当てはまり）: RMM1 相関 {corr(pr[:, 0], rmm[:, 0]):.3f}・RMM2 相関 {corr(pr[:, 1], rmm[:, 1]):.3f}")
    ph = lambda r: (np.floor(((np.degrees(np.arctan2(r[:, 1], r[:, 0])) % 360) / 45)).astype(int))
    ok = np.isfinite(pr[:, 0]) & np.isfinite(rmm[:, 0]) & (np.hypot(*rmm.T) >= 1)
    print(f"位相の一致率（JMA の振幅≥1の日）: {float(np.mean(ph(pr[ok]) == ph(rmm[ok]))):.3f}")
    np.savez(OUT, patterns=pat, norm=norm, coef=coef, lon=np.arange(0, 360, 2.5), first=str(days[0]), last=str(days[-1]))
    print("保存:", OUT)


if __name__ == "__main__":
    main()
