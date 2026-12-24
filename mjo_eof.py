"""MJO の RMM（Wheeler and Hendon 2004）の EOF を、観測（NOAA 補間 OLR・NCEP/NCAR 再解析の 850・200hPa 東西風）から作る。

手順（WH04 に従う簡易再現。値は BoM の公式 RMM とは少し違いうる）:
 1. 赤道域（15°S–15°N）の東西平均でなく**緯度平均**を取り、OLR・u850・u200 の経度分布 [時間, 経度144] にする（2.5°格子）。
 2. 各変数・経度ごとに、全期間の平均と年周期の最初の3つの調和成分（季節変化）を引き、さらに**直前120日の平均**（ENSO など低周波の除去）を引く。
 3. 各変数を、経度方向に平均した分散の平方根で割って規格化する（3変数の寄与をそろえる）。
 4. 3変数をつなげた [時間, 144×3] に対して、EOF（特異値分解）を求め、第1・第2モードを RMM1・RMM2 とする。
 5. 符号は、WH04 の規約（RMM1>0 でインドネシア付近の対流が活発・位相が反時計回りに進む）にそろえる。
期間: 1979–2001（WH04 と同じ）。出力: data/mjo_eof.npz（EOF・規格化係数・季節変化の係数）。

観測データ: NOAA PSL（OPeNDAP）の interp_OLR/olr.day.mean.nc（Liebmann and Smith 1996・1974〜2022-12）と ncep.reanalysis/pressure/uwnd.YYYY.nc（Kalnay et al. 1996）。
使い方: python mjo_eof.py
"""
import os
import sys

import numpy as np
import xarray as xr

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "mjo_eof.npz")
PSL = "https://psl.noaa.gov/thredds/dodsC/Datasets"
Y0, Y1 = 1979, 2001
LAT_BAND = (-15.0, 15.0)
NLON = 144


def band_mean(da):
    """緯度 -15〜15° の平均（緯度でソートして slice）。戻り値 [時間, 経度]。"""
    da = da.sortby("lat").sel(lat=slice(*LAT_BAND))
    return da.mean("lat")


CACHE = os.path.join(ROOT, "data", "mjo_obs")


def _retry(fn, tries=4):
    """OPeNDAP は通信が止まることがあるので、タイムアウト（DODSRC）と再試行を付ける。"""
    for i in range(tries):
        try:
            return fn()
        except Exception as e:
            print(f"    再試行 {i + 1}/{tries}: {str(e)[:80]}", flush=True)
    raise RuntimeError("取得に失敗しました（通信を確認して再実行。取得済みの年はキャッシュされています）")


def _cached(name, fn):
    """年ごとの取得結果を data/mjo_obs/ に保存（途中で止まっても続きから）。"""
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, name + ".nc")
    if os.path.exists(p):
        return xr.load_dataarray(p)
    da = _retry(fn)
    da.to_netcdf(p + ".tmp")
    os.replace(p + ".tmp", p)
    return da


def load_obs():
    """1979–2001 の日別 OLR・u850・u200（緯度平均・[時間, 経度144]）と日付。"""
    def get_olr():
        d = xr.open_dataset(f"{PSL}/interp_OLR/olr.day.mean.nc")["olr"].sel(time=slice(f"{Y0}-01-01", f"{Y1}-12-31"))
        return band_mean(d).load().rename("olr")
    olr = _cached("olr", get_olr)
    print("  OLR 取得", flush=True)
    us = {850: [], 200: []}
    for y in range(Y0, Y1 + 1):
        for lv in us:
            def get(y=y, lv=lv):
                ds = xr.open_dataset(f"{PSL}/ncep.reanalysis/pressure/uwnd.{y}.nc")["uwnd"]
                return band_mean(ds.sel(level=lv)).load().rename("u")
            us[lv].append(_cached(f"u{lv}_{y}", get))
        print(f"  uwnd {y} 取得", flush=True)
    u850, u200 = xr.concat(us[850], "time"), xr.concat(us[200], "time")
    # 日平均の時刻が 00Z 固定でない場合があるので、日付で合わせる
    t = olr.time.dt.floor("D")
    olr = olr.assign_coords(time=t)
    for u in (u850, u200):
        u["time"] = u.time.dt.floor("D")
    common = np.intersect1d(np.intersect1d(olr.time.values, u850.time.values), u200.time.values)
    sel = lambda a: a.sel(time=common).values.astype("float64")
    return sel(olr), sel(u850), sel(u200), common


def seasonal_fit(x, doy, n_harm=3):
    """全期間の平均＋年周期の調和 n_harm 個の最小二乗の当てはめ。戻り値: 係数 [1+2*n_harm, 経度]。欠測（NaN）は除いて当てはめる。"""
    w = 2 * np.pi * doy / 365.25
    cols = [np.ones_like(w)] + [f(h * w) for h in range(1, n_harm + 1) for f in (np.cos, np.sin)]
    A = np.stack(cols, axis=1)
    coef = np.zeros((A.shape[1], x.shape[1]))
    for j in range(x.shape[1]):
        ok = np.isfinite(x[:, j])
        coef[:, j] = np.linalg.lstsq(A[ok], x[ok, j], rcond=None)[0]
    return coef


def seasonal_eval(coef, doy, n_harm=3):
    w = 2 * np.pi * doy / 365.25
    cols = [np.ones_like(w)] + [f(h * w) for h in range(1, n_harm + 1) for f in (np.cos, np.sin)]
    return np.stack(cols, axis=1) @ coef


def remove_trailing_mean(a, n=120):
    """直前 n 日（当日を含まない）の平均を引く。先頭の n 日は NaN にする。"""
    out = np.full_like(a, np.nan)
    c = np.cumsum(np.nan_to_num(a), axis=0)
    cnt = np.cumsum(np.isfinite(a), axis=0)
    for t in range(n, a.shape[0]):
        s = c[t - 1] - (c[t - n - 1] if t - n - 1 >= 0 else 0)
        k = cnt[t - 1] - (cnt[t - n - 1] if t - n - 1 >= 0 else 0)
        with np.errstate(invalid="ignore", divide="ignore"):
            out[t] = a[t] - s / k
    return out


def main():
    print("観測の取得（OPeNDAP）…", flush=True)
    olr, u850, u200, days = load_obs()
    doy = (days - days.astype("datetime64[Y]")).astype("timedelta64[D]").astype(int) + 1
    fields = {"olr": olr, "u850": u850, "u200": u200}
    anom, coefs = {}, {}
    for k, x in fields.items():
        coefs[k] = seasonal_fit(x, doy)
        a = x - seasonal_eval(coefs[k], doy)
        anom[k] = remove_trailing_mean(a, 120)
    ok = np.all([np.isfinite(anom[k]).all(axis=1) for k in anom], axis=0)
    norm = {k: float(np.sqrt(np.nanmean(anom[k][ok] ** 2))) for k in anom}
    X = np.concatenate([anom[k][ok] / norm[k] for k in ("olr", "u850", "u200")], axis=1)         # [時間, 144*3]
    X = X - X.mean(axis=0)
    U, S, Vt = np.linalg.svd(X, full_matrices=False)
    var = S ** 2 / np.sum(S ** 2)
    pc = U[:, :2] * S[:2]
    eof = Vt[:2]
    print(f"サンプル {ok.sum()}日・分散寄与 第1 {var[0]:.1%}・第2 {var[1]:.1%}（WH04: 12.8%・12.2%）", flush=True)
    # 符号: EOF1 は OLR の最小がインドネシア付近（100〜150°E）側にくるように・EOF2 は西太平洋〜日付変更線（150°E〜180°）の OLR が インド洋（50〜100°E）より低くなるように
    lon = np.arange(NLON) * 2.5
    olr_e = eof[:, :NLON]
    s1 = 1.0 if olr_e[0][(lon >= 100) & (lon <= 150)].mean() < 0 else -1.0
    s2 = 1.0 if olr_e[1][(lon >= 150) & (lon <= 180)].mean() < olr_e[1][(lon >= 50) & (lon <= 100)].mean() else -1.0
    eof[0] *= s1
    eof[1] *= s2
    pc[:, 0] *= s1
    pc[:, 1] *= s2
    # 検算: 東進する MJO では、角度が時間とともに増える（反時計回り）。PC1 のあとに PC2 が遅れてピークになる＝ corr(PC1(t), PC2(t+τ)) が τ≈10日で正
    p1, p2 = pc[:, 0] / pc[:, 0].std(), pc[:, 1] / pc[:, 1].std()
    lag = {tau: float(np.mean(p1[:-tau] * p2[tau:])) for tau in (5, 10, 15)}
    ang = np.unwrap(np.arctan2(p2, p1))
    print("ラグ相関 corr(PC1(t), PC2(t+τ)):", {k: round(v, 3) for k, v in lag.items()}, "（τ≈10日で正なら反時計回り）", flush=True)
    print("EOF1 OLR 最小の経度:", float(lon[np.argmin(eof[0][:NLON])]), "・EOF2 OLR 最小の経度:", float(lon[np.argmin(eof[1][:NLON])]), flush=True)
    sd = [float(pc[:, 0].std()), float(pc[:, 1].std())]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    np.savez_compressed(OUT, eof=eof, norm=np.array([norm["olr"], norm["u850"], norm["u200"]]), pc_sd=np.array(sd), var=var[:2],
                        coef_olr=coefs["olr"], coef_u850=coefs["u850"], coef_u200=coefs["u200"], lon=lon, lag=np.array(list(lag.values())))
    print("保存:", os.path.relpath(OUT, ROOT))
    if lag[10] <= 0:
        print("警告: 位相の進み方が逆（時計回り）。符号の規約を見直すこと", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
