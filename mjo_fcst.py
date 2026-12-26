"""MJO の予測の位相図（CFSv2・RMM 型の簡易版）。

手順（mjo_eof.py の観測パターンを使う）:
1. CFSv2 の日別予報（time_grib: ulwtoa・wnd850・wnd200）から、15°S–15°N 平均の OLR・850hPa東西風・200hPa東西風を取る（4メンバー×30日）
2. **リード時間ごとのモデルの偏り**を引く: 過去の同じ季節（±約45日）の予報（約40初期日）と、同じ日の観測（CDAS・fetch_cdas.py）との差の平均
   （モデルの気候値を基準にする方針。観測の季節変化を引いたあとの偏差で比べる）
3. 観測（CDAS）の直前の日々と予報をつなぎ、季節変化と直前120日平均を引き、規格化して、観測パターンへ当てはめる → RMM1・RMM2
4. 位相図: 4メンバーの軌跡・アンサンブル平均・直近の観測（気象庁の RMM があれば）をつなげて描く

**これは気象庁・NOAA・豪気象局いずれの公式の RMM でもない簡易版**。パターンは気象庁の RMM に回帰して作った（mjo_eof.py・独立した後半期間での相関は RMM1 0.78・RMM2 0.67 程度）ため、
位相図の絶対値は気象庁の RMM と少し違う。ENSO の成分の除去は直前120日平均の除去だけ。
保存: data/mjo_fcst/{初期日}_{変数}.npz（予報の日平均）・data/mjo_fcst/bias_{初期日}.npz（モデルの偏り）
出力: output/mjo_fcst_cfs_{初期日}.png・.json
使い方: python mjo_fcst.py --target 20261224
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import urllib.error
from concurrent.futures import ThreadPoolExecutor

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pygrib  # noqa: E402

import fetch_cfs  # noqa: E402
import fetch_daily  # noqa: E402
import mjo_eof as E  # noqa: E402
import mjo_obs  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "data", "mjo_fcst_v2")          # v2: 風の記録の並び（U・V が交互のブロック）を正しく読む版。旧 data/mjo_fcst は誤り
OUT = os.path.join(HERE, "output")
NDAY, PER_DAY = 30, 4
NREC = NDAY * PER_DAY
MEMBERS = (1, 2, 3, 4)
SRC = [("olr", "ulwtoa", 1.0), ("u850", "wnd850", 1.0), ("u200", "wnd200", 1.0)]       # E.VARS の順（olr・u850・u200）
LAT_SEL = E.LAT_SEL


def fetch_member(date, member):
    """1初期日・1メンバーの [30日, 3変数, 144経度]（15°S–15°N 平均の日平均）。取れなければ None。

    風のファイル（wnd850・wnd200）は U と V がブロックごとに交互に並ぶ（U 6〜24h → V 6〜24h → U 30〜360h → V … → U 366〜720h …）ので、
    idx から U の 6〜720 時間の記録だけを選び、連続する範囲ごとに取る。
    """
    out = np.full((NDAY, len(SRC), 144), np.nan, dtype="float32")
    rg = None
    for vi, (_, name, scale) in enumerate(SRC):
        key = f"cfs.{date}/00/time_grib_{member:02d}/{name}.{member:02d}.{date}00.daily.grb2"
        try:
            idx = fetch_cfs.http(fetch_cfs.BASE + key + ".idx").decode().splitlines()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            raise
        offs = [int(line.split(":")[1]) for line in idx]
        want = []                                                             # (予報時間, 開始, 終了) U/ULWRF の 6〜720 時間
        for i, line in enumerate(idx):
            f = line.split(":")
            if f[3] not in ("UGRD", "ULWRF"):
                continue
            m = re.match(r"(\d+) hour", f[5])
            if not m or not (6 <= int(m.group(1)) <= NDAY * 24):
                continue
            end = offs[i + 1] if i + 1 < len(offs) else None
            want.append((int(m.group(1)), offs[i], end))
        want.sort()
        if len(want) < NREC:
            return None
        want = want[:NREC]
        recs = {}
        j = 0
        while j < NREC:                                                       # 連続している記録をまとめて1回で取る
            k = j
            while k + 1 < NREC and want[k][2] == want[k + 1][1]:
                k += 1
            data = fetch_cfs.http(fetch_cfs.BASE + key, rng=f"bytes={want[j][1]}-{want[k][2] - 1}")
            for q in range(j, k + 1):
                recs[q] = data[want[q][1] - want[j][1]:want[q][2] - want[j][1]]
            j = k + 1
        arr = None
        for i in range(NREC):
            g = pygrib.fromstring(recs[i])
            if arr is None:
                arr = np.empty((NREC,) + g.values.shape, dtype="float32")
                lat, lon = g.latlons()
                rg = fetch_daily.make_regrid(lat[:, 0], lon[0, :])
            arr[i] = g.values
        daily = rg(arr.reshape(NDAY, PER_DAY, *arr.shape[1:]).mean(1)) * scale          # [30, 73, 144]
        out[:, vi] = np.nanmean(daily[:, LAT_SEL], axis=1)
    return out


def get_fcst(date):
    """[メンバー(4), 30日, 3, 144]。キャッシュあり。取れないメンバーは NaN。"""
    path = os.path.join(DIR, f"{date}.npz")
    if os.path.exists(path):
        return np.load(path)["arr"]
    res = [fetch_member(date, m) for m in MEMBERS]
    if all(r is None for r in res):
        return None
    arr = np.stack([r if r is not None else np.full((NDAY, len(SRC), 144), np.nan, dtype="float32") for r in res])
    os.makedirs(DIR, exist_ok=True)
    np.savez_compressed(path, arr=arr)
    return arr


def past_inits(target, nback=3, half=6):
    """同じ季節の過去の初期日（7日おき・目標日の 364日×年 前の前後 half 週）と、直近（観測が予報期間を覆う分）。"""
    t = dt.datetime.strptime(target, "%Y%m%d").date()
    out = []
    for y in range(1, nback + 1):
        for j in range(-half, half + 1):
            out.append(t - dt.timedelta(days=364 * y) + dt.timedelta(days=7 * j))
    for k in (5, 6, 7):                                                     # 同じ年の直近（予報の30日後までが観測の範囲内のもの）
        out.append(t - dt.timedelta(days=7 * k))
    return sorted(set(out))


def bias(target, days, x, coef, workers=6):
    """リード時間ごとのモデルの偏り [30, 3, 144]（予報の偏差 − 観測の偏差を、過去の初期日で平均）。"""
    path = os.path.join(DIR, f"bias_{target}.npz")
    if os.path.exists(path):
        return np.load(path)["bias"]
    dev_obs = E.deseason(days, x, coef)                                      # 観測の偏差（季節変化を引いたもの）
    idx = {d: i for i, d in enumerate(days)}
    inits = [d for d in past_inits(target) if d >= days[0] and d + dt.timedelta(days=NDAY) <= days[-1]]
    with ThreadPoolExecutor(workers) as ex:
        fc = list(ex.map(lambda d: get_fcst(d.strftime("%Y%m%d")), inits))
    diffs = []
    for d, f in zip(inits, fc):
        if f is None:
            continue
        # 予報の偏差: 予報から、その日付の観測の季節変化（調和の当てはめ値）を引く
        vd = [d + dt.timedelta(days=i) for i in range(NDAY)]
        seas = np.tensordot(E.harmonics(vd), coef, axes=(1, 0))                # [30, 3, 144]
        fdev = f - seas[None]
        ob = np.array([dev_obs[idx[v]] for v in vd])
        diffs.append(np.nanmean(fdev, axis=0) - ob)                           # メンバー平均 − 観測
    print(f"モデルの偏り: 過去の初期日 {len(diffs)}件（{inits[0]}〜{inits[-1]}）", flush=True)
    b = np.nanmean(np.array(diffs), axis=0)
    np.savez(path, bias=b, n=len(diffs))
    return b


def forecast_rmm(target, bg=E.BG_DAYS):
    """メンバーごとの RMM [4, 30, 2]・観測を含む日付・検証用の情報。"""
    days, x = E.load_cdas()
    eof = np.load(E.OUT)
    pat, norm, coef = eof["patterns"], eof["norm"], eof["coef"]
    t = dt.datetime.strptime(target, "%Y%m%d").date()
    f = get_fcst(target)
    if f is None:
        raise SystemExit(f"{target} の予報が取れません")
    b = bias(target, days, x, coef)
    # 観測（初期日の前日まで）＋予報（初期日から30日）
    hist = [i for i, d in enumerate(days) if d < t][-(bg + 5):]
    hd = [days[i] for i in hist]
    fd = [t + dt.timedelta(days=i) for i in range(NDAY)]
    res = np.full((len(MEMBERS), NDAY, 2), np.nan)
    allday = hd + fd
    seas = np.tensordot(E.harmonics(allday), coef, axes=(1, 0))
    for m in range(len(MEMBERS)):
        if not np.isfinite(f[m]).all():
            continue
        dev_f = f[m] - seas[len(hd):] - b                                    # 偏りを引いた予報の偏差
        dev = np.concatenate([E.deseason(hd, x[hist], coef), dev_f])
        a = E.remove_background(dev, bg)
        a, _ = E.normalize(a, norm)
        res[m] = E.project(a[len(hd):], pat)
    return res, fd, days, x


def draw(res, fd, obs_rows, out_png, target, nb):
    """位相図: 直近の観測（気象庁 RMM があれば）・各メンバーの軌跡・アンサンブル平均（5日ごとに印）。"""
    fig, ax = plt.subplots(figsize=(7.6, 7.8))
    lim = 3.5
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    th = np.linspace(0, 2 * np.pi, 200)
    ax.fill(np.cos(th), np.sin(th), color="#e6e6e6", zorder=0)
    for k in range(8):
        a = np.deg2rad(k * 45)
        ax.plot([np.cos(a), lim * np.cos(a)], [np.sin(a), lim * np.sin(a)], color="#888888", lw=0.8, zorder=1)
    for ph, ang in zip(range(1, 9), (202.5, 247.5, 292.5, 337.5, 22.5, 67.5, 112.5, 157.5)):
        a = np.deg2rad(ang)
        ax.text(0.86 * lim * np.cos(a), 0.86 * lim * np.sin(a), f"{ph}\n{mjo_obs.REGION[ph]}", ha="center", va="center", fontsize=9, color="#333333")
    ax.axhline(0, color="#555555", lw=0.6)
    ax.axvline(0, color="#555555", lw=0.6)
    if obs_rows:
        ox, oy = [r[1] for r in obs_rows], [r[2] for r in obs_rows]
        ax.plot(ox, oy, color="#111111", lw=1.6, zorder=4, label="観測（気象庁の RMM・直近）")
    cols = ["#e8742c", "#2a8fd0", "#2f9e5a", "#9a5bc8"]
    for m in range(res.shape[0]):
        if np.isfinite(res[m]).all():
            ax.plot(res[m, :, 0], res[m, :, 1], color=cols[m], lw=0.9, alpha=0.75, zorder=3, label=f"メンバー{m + 1}" if m < 4 else None)
    mean = np.nanmean(res, axis=0)
    ax.plot(mean[:, 0], mean[:, 1], color="#c0182b", lw=2.6, zorder=6, label="アンサンブル平均")
    for i in range(0, len(fd), 5):
        ax.scatter([mean[i, 0]], [mean[i, 1]], s=26, color="#c0182b", zorder=7)
        ax.annotate(f"{fd[i].month}/{fd[i].day}", (mean[i, 0], mean[i, 1]), textcoords="offset points", xytext=(5, 5), fontsize=8, zorder=8)
    ax.set_xlabel("RMM1")
    ax.set_ylabel("RMM2")
    ax.legend(loc="lower left", fontsize=8, framealpha=0.9)
    t = dt.datetime.strptime(target, "%Y%m%d")
    ax.set_title(f"MJO の予測の位相図（CFSv2・簡易版）　{t.year}年{t.month}月{t.day}日 00Z 初期値・{nb}メンバー", fontsize=11.5)
    fig.text(0.01, 0.01, "NOAA/NCEP CFSv2 と CFS 解析（CDAS）を加工して作成（NOAA の推奨を示すものではない）。観測（黒線）は気象庁（東京気候センター）の RMM を加工して作成。気象庁・NOAA・豪気象局いずれの公式の RMM・予報でもない簡易版。\n"
             "パターンは気象庁の RMM に回帰して作成（観測期間 2023年5月〜）。リード時間ごとのモデルの偏りを過去の同季節の予報から引いた。個々の日の天気は予測できない。\n"
             "反時計回りに進むとき MJO は東へ進む。円の外側ほど明瞭。予報が進むほどメンバー間のばらつきが大きくなる。", fontsize=6.8, va="bottom", color="#444444")
    fig.subplots_adjust(bottom=0.12)
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(out_png, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--soft", action="store_true", help="失敗しても終了コード0で終わる（パイプラインを止めない）")
    a = ap.parse_args()
    try:
        run(a)
    except BaseException as e:                                                   # SystemExit も含めて、soft のときは握りつぶす
        if not a.soft or isinstance(e, KeyboardInterrupt):
            raise
        print(f"MJOの予測に失敗（続行）: {type(e).__name__}: {e}", flush=True)


def run(a):
    res, fd, days, x = forecast_rmm(a.target)
    t = dt.datetime.strptime(a.target, "%Y%m%d").date()
    obs = [r for r in mjo_obs.read_rows() if t - dt.timedelta(days=25) <= r[0] < t]
    nb = int(np.isfinite(res[:, 0, 0]).sum())
    png = os.path.join(OUT, f"mjo_fcst_cfs_{a.target}.png")
    draw(res, fd, obs, png, a.target, nb)
    mean = np.nanmean(res, axis=0)
    amp = np.hypot(mean[:, 0], mean[:, 1])
    ph = lambda r1, r2: int([5, 6, 7, 8, 1, 2, 3, 4][int((np.degrees(np.arctan2(r2, r1)) % 360) // 45)])
    rows = [{"date": fd[i].isoformat(), "lead": i, "rmm1": round(float(mean[i, 0]), 3), "rmm2": round(float(mean[i, 1]), 3),
             "amp": round(float(amp[i]), 3), "phase": ph(mean[i, 0], mean[i, 1]),
             "spread": round(float(np.nanstd(res[:, i, :], axis=0).mean()), 3)} for i in range(len(fd))]
    json.dump({"init": a.target, "members": nb, "image": os.path.basename(png), "rows": rows, "region": mjo_obs.REGION,
               "generated": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}, open(os.path.join(OUT, f"mjo_fcst_cfs_{a.target}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    shutil.copy(os.path.join(OUT, f"mjo_fcst_cfs_{a.target}.json"), os.path.join(OUT, "mjo_fcst_cfs_latest.json"))     # 画面（mjo.js）が読む固定名
    print("出力:", png)
    for r in rows[::5]:
        print(r["date"], "RMM1 %+.2f RMM2 %+.2f 振幅 %.2f 位相%d ばらつき %.2f" % (r["rmm1"], r["rmm2"], r["amp"], r["phase"], r["spread"]))


if __name__ == "__main__":
    main()
