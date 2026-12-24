"""CFSv2 月平均の海面気圧（PRMSL）を取得する（PJ パターン指数用）。

既存の月平均（data/cfs_monthly）には海面気圧が無く、変数を足すと配列の形が変わって既存の処理に影響するので、**別ファイル**に保存する。
取り方は fetch_cfs.py と同じ（AWS の月平均 pgbf から PRMSL のレコードだけ範囲取得・2.5°格子へ補間）。気候値用に、対象と同時期の過去の初期日（前後15日）も取る。
保存: data/cfs_msl/{初期日}.npz  arr[メンバー(4), リード月(7), 緯(73), 経(144)]（hPa）
使い方: python fetch_msl.py --target 20261217
"""
import argparse
import os
import sys
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import fetch_cfs

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "cfs_msl")
PATTERN = r":PRMSL:mean sea level:"


def fetch_init_msl(date, leads):
    """1初期日分（4メンバー×リード月）の海面気圧（hPa）。取れない所は NaN。"""
    arr = np.full((len(fetch_cfs.MEMBERS), leads, len(fetch_cfs.LAT), len(fetch_cfs.LON)), np.nan, dtype="float32")
    tasks = []
    for mi, m in enumerate(fetch_cfs.MEMBERS):
        files = fetch_cfs.list_month_files(date, m)
        for li, key in enumerate(files.get("pgbf", [])[:leads]):
            tasks.append((mi, li, key))

    def run(t):
        mi, li, key = t
        msg = fetch_cfs.fetch_file(key, [(PATTERN, None)]).get(PATTERN)
        if msg is not None:
            arr[mi, li] = fetch_cfs.to_grid(msg, lambda a: a / 100.0)

    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(run, tasks))
    return arr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, help="対象の初期日 YYYYMMDD（00Z）")
    ap.add_argument("--years", default="2019-2025")
    ap.add_argument("--window", type=int, default=15)
    ap.add_argument("--leads", type=int, default=7)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--soft", action="store_true", help="取得に失敗しても終了コード0で終わる（パイプラインを止めない。PJ 指数が出ないだけ）")
    a = ap.parse_args()
    y0, _, y1 = a.years.partition("-")
    years = range(int(y0), int(y1 or y0) + 1)
    os.makedirs(OUT_DIR, exist_ok=True)
    dates = fetch_cfs.analog_dates(a.target, years, a.window)
    t0 = time.time()
    failed = []
    for i, d in enumerate(dates):
        path = os.path.join(OUT_DIR, f"{d}.npz")
        if os.path.exists(path) and not a.force:
            continue
        if not os.path.exists(os.path.join(fetch_cfs.OUT_DIR, f"{d}.npz")):
            continue                                        # 既存の月平均が無い日（AWS に無い・読めない日）は気候値にも使わないので飛ばす
        try:
            arr = fetch_init_msl(d, a.leads)
        except Exception as e:
            net = isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError)) and not (isinstance(e, urllib.error.HTTPError) and e.code in (403, 404))
            print(f"[{i + 1}/{len(dates)}] {d} {'通信失敗' if net else '読めない(飛ばす)'}: {e}", file=sys.stderr)
            if net:
                failed.append(d)
            continue
        if np.isnan(arr).all():
            print(f"[{i + 1}/{len(dates)}] {d} データなし", file=sys.stderr)
            continue
        np.savez_compressed(path + ".tmp.npz", arr=arr, lat=fetch_cfs.LAT, lon=fetch_cfs.LON)
        os.replace(path + ".tmp.npz", path)
        print(f"[{i + 1}/{len(dates)}] {d} 保存 欠損率{np.isnan(arr).mean():.2%} 経過{time.time() - t0:.0f}s", flush=True)
    if failed:
        print(f"取得失敗 {len(failed)}件（再実行で取り直せる）: {failed[:5]}...", file=sys.stderr)
        sys.exit(0 if a.soft else 1)


if __name__ == "__main__":
    main()
