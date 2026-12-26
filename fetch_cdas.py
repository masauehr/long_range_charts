"""NOAA CFSv2 の解析値（CDAS・AWS `noaa-cfs-pds` の cdas.YYYYMMDD）から、MJO 指数（RMM 型）用の日別の観測値を取る。

NOAA PSL（観測の OLR・東西風の配信元）が 2026-12 に応答しないため、AWS 上の CFS の解析で代用する。
- 東西風 850・200hPa: pgrbanl（解析値）。00Z と 12Z の平均を日平均とみなす
- OLR: sfluxgrbf06 の ULWRF（大気上端・0-6時間平均）。00Z と 12Z の平均
- 2.5° 格子（73×144）へ補間して保存: data/cdas/{YYYYMMDD}.npz  u850, u200, olr（緯度73×経度144）
- CDAS は 2023-04-22 以降のみ。取得済みの日はスキップ。通勤時間帯（16:15〜17:30）は止まる。
使い方: python fetch_cdas.py --start 20230501 --end 20261225 [--workers 8]
"""
import argparse
import datetime as dt
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pygrib

import fetch_cfs
import fetch_daily

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "cdas")
CYCLES = ["00", "12"]
FIRST = "20230422"


def quiet_wait():
    """通勤時間帯（平日の 16:15〜17:30）は取得を止める。土日は止めない。"""
    while True:
        n = dt.datetime.now()
        m = n.hour * 60 + n.minute
        if n.weekday() < 5 and 16 * 60 + 15 <= m < 17 * 60 + 30:
            time.sleep(60)
        else:
            return


def fetch_msg(key, match):
    """idx から match(行のフィールド) に合う最初のメッセージを範囲指定で取り、pygrib のメッセージを返す。"""
    idx = fetch_cfs.http(fetch_cfs.BASE + key + ".idx").decode().splitlines()
    offs = [int(line.split(":")[1]) for line in idx]
    for i, line in enumerate(idx):
        if match(line.split(":")):
            later = [o for o in offs if o > offs[i]]                      # idx は並びが昇順とは限らない（128.1 のような枝番あり）ので、次に大きい位置まで
            end = min(later) - 1 if later else ""
            data = fetch_cfs.http(fetch_cfs.BASE + key, rng=f"bytes={offs[i]}-{end}")
            return pygrib.fromstring(data)
    raise KeyError(f"{key} に該当なし")


def fetch_day(day):
    path = os.path.join(OUT, f"{day}.npz")
    if os.path.exists(path):
        return day, "skip"
    quiet_wait()
    acc = {"u850": [], "u200": [], "olr": []}
    rg = None
    for cyc in CYCLES:
        base = f"cdas.{day}/cdas1.t{cyc}z."
        for name, lev in (("u850", "850 mb"), ("u200", "200 mb")):
            g = fetch_msg(base + "pgrbanl.grib2", lambda f, lev=lev: f[3] == "UGRD" and f[4] == lev and f[5].startswith("anl"))
            if rg is None:
                lat, lon = g.latlons()
                rg = fetch_daily.make_regrid(lat[:, 0], lon[0, :])
            acc[name].append(rg(g.values))
        g = fetch_msg(base + "sfluxgrbf06.grib2", lambda f: f[3] == "ULWRF" and f[4] == "top of atmosphere" and "0-6 hour ave" in f[5])
        acc["olr"].append(rg(g.values))
    os.makedirs(OUT, exist_ok=True)
    np.savez_compressed(path + ".tmp.npz", **{k: np.mean(v, axis=0).astype("float32") for k, v in acc.items()})
    os.replace(path + ".tmp.npz", path)
    return day, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="20230501")
    ap.add_argument("--end", default=(dt.date.today() - dt.timedelta(days=2)).strftime("%Y%m%d"))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--soft", action="store_true", help="失敗があっても終了コード0で終わる（パイプラインを止めない）")
    a = ap.parse_args()
    d0, d1 = dt.datetime.strptime(max(a.start, FIRST), "%Y%m%d").date(), dt.datetime.strptime(a.end, "%Y%m%d").date()
    days = [(d0 + dt.timedelta(days=i)).strftime("%Y%m%d") for i in range((d1 - d0).days + 1)]
    todo = [d for d in days if not os.path.exists(os.path.join(OUT, f"{d}.npz"))]
    print(f"{len(days)}日中 未取得 {len(todo)}日", flush=True)
    ok = bad = 0
    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(fetch_day, d): d for d in todo}
        for f in as_completed(futs):
            try:
                f.result()
                ok += 1
            except Exception as e:
                bad += 1
                print(f"  失敗 {futs[f]}: {type(e).__name__}: {e}", flush=True)
            if (ok + bad) % 50 == 0:
                print(f"  {ok + bad}/{len(todo)}（失敗{bad}）{time.time() - t0:.0f}秒", flush=True)
    print(f"完了: 成功{ok}・失敗{bad}", flush=True)
    if bad and not a.soft:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
