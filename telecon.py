"""テレコネクション指数・海面水温指数の予報を作る。すべて**簡易版**（NOAA/CPC・気象庁などの公式の指数とは値が違う）。

500hPa 高度（z500）の偏差から:
  PNA = ¼[Z*(20°N,160°W) − Z*(45°N,165°W) + Z*(55°N,115°W) − Z*(30°N,85°W)]      太平洋・北米パターン（Wallace and Gutzler 1981 の点の組み合わせ）
  WP  = ½[Z*(60°N,155°E) − Z*(30°N,155°E)]                                          西太平洋パターン
  EU  = −¼Z*(55°N,20°E) + ½Z*(55°N,75°E) − ¼Z*(40°N,145°E)                          ユーラシアパターン
  AO（簡易）  = −Z*(65°N以北の面積平均)                                              北極振動の簡易版。極が低いとき正（本来は海面気圧・1000hPa高度の EOF）
  NAO（簡易） = Z*(35–45°N・50°W–10°W の平均) − Z*(55–70°N・50°W–10°W の平均)       北大西洋振動の簡易版（自前の定義。論文の点ではない）
  PJ  = SLP*(横浜 35.4°N・139.6°E) − SLP*(恒春 22.0°N・120.7°E)                     太平洋・日本パターン（Kubota ら。観測点の海面気圧差。ここでは最寄りの格子で代用）
  SRP（簡易） = V200*(40–45°N・100–110°E の平均)                                     シルクロードパターンの簡易版。Lu ら（2002）の1点（42.5°N・105°E）の200hPa南北風を周辺の平均で近似
海面水温（CFS は海面付近の水温 pot5）の偏差から:
  IOD（DMI）  = SST*(50–70°E・10°S–10°N) − SST*(90–110°E・10°S–0°)                  インド洋ダイポール（Saji ら 1999 の定義どおり）
  インド洋全域 = SST*(40–100°E・20°S–20°N の平均)                                    領域は目安（公式の定義ではない）
  Z*・SST*・V200*: 偏差。海面水温は海の格子だけの面積平均（陸は除く）。V200 は CFS では流線関数 ψ から v=∂ψ/∂x で求め、CPS4・ECMWF では取得済みの風から直接。
各期間（CFS 月平均 M1〜Q1・週平均 W1〜W4・CPS4/ECMWF L1〜）について、予報のアンサンブル平均と各メンバー、気候値の分布（標準偏差・平均予報の位置［下から何%］・標準化値）を出す。
海面水温の指数は CFS 週平均には無い（週平均の SST を取得していない）ので、月平均の系列だけ。
入力: CFS 月平均 data/cfs_monthly・CFS 日別 data/cfs_daily・CPS4/ECMWF（ローカル）data/c3s。気候値は charts.py・weekly.py・cps4.py と同じ方法。
出力: output/telecon_{系列}_{初期日}.json（画面の「テレコネクション」ページが読む）。
使い方: python telecon.py --series cfs_month cfs_week --init 20261116   /   python telecon.py --series cps4 ecmwf --init 20261201
"""
import argparse
import datetime as dt
import json
import os

import numpy as np

import charts
import clim
import weekly

# kind: 指数の作り方。pts=点の組み合わせ（lat, lon, 重み）、boxes=領域平均の組み合わせ（lat0, lat1, lon0, lon1, 重み。経度は東経0〜360）
INDICES = {
    "PNA": dict(label="PNA（太平洋・北米パターン）", var="z500", unit="gpm", pts=[(20, -160, 0.25), (45, -165, -0.25), (55, -115, 0.25), (30, -85, -0.25)],
                season="冬に意味が大きい", simple="Wallace and Gutzler（1981）の点の組み合わせ",
                note="正: アリューシャン付近（45°N・165°W）の高度が低く、北米西部（55°N・115°W）が高い。"),
    "WP": dict(label="WP（西太平洋パターン）", var="z500", unit="gpm", pts=[(60, 155, 0.5), (30, 155, -0.5)],
               season="冬に意味が大きい", simple="2点の組み合わせ",
               note="正: 日本の北東（60°N・155°E）の高度が高く、日本の東（30°N・155°E）が低い。"),
    "EU": dict(label="EU（ユーラシアパターン）", var="z500", unit="gpm", pts=[(55, 20, -0.25), (55, 75, 0.5), (40, 145, -0.25)],
               season="冬に意味が大きい", simple="3点の組み合わせ",
               note="正: 中央シベリア（55°N・75°E）の高度が高く、欧州北部（55°N・20°E）と日本付近（40°N・145°E）が低い。"),
    "AO": dict(label="AO（北極振動・簡易版）", var="z500", unit="gpm", boxes=[(65, 90, 0, 360, -1.0)],
               season="冬（12〜2月）に意味が大きい", simple="北緯65°以北の500hPa高度の面積平均の符号を反転（本来は海面気圧か1000hPa高度の EOF）",
               note="正: 北極域の高度が低く（極渦が強く）、寒気が極域に閉じ込められやすい。負: 極域の高度が高く、寒気が中緯度へ流れ出しやすい（日本の寒波の背景になることがある）。"),
    "NAO": dict(label="NAO（北大西洋振動・簡易版）", var="z500", unit="gpm", boxes=[(35, 45, 310, 350, 1.0), (55, 70, 310, 350, -1.0)],
                season="冬（12〜2月）に意味が大きい", simple="このサイト独自の2領域の差（論文の点ではない）",
                note="正: アイスランド付近（55–70°N・50°W–10°W）の高度が低く、アゾレス付近（35–45°N・50°W–10°W）が高い。欧州の天候が中心で、日本への影響は小さい。"),
    "PJ": dict(label="PJ（太平洋・日本パターン）", var="msl", unit="hPa", pts=[(35.4, 139.6, 1.0), (22.0, 120.7, -1.0)],
               season="夏（6〜8月）に意味が大きい", simple="横浜−恒春（台湾）の海面気圧差（Kubota ら）。観測点ではなくモデルの最寄りの格子で代用（CFS は2.5°格子で粗い）",
               note="正: 日本付近（横浜）の海面気圧が高く、台湾南部（恒春）が低い。フィリピン周辺の対流が活発で、日本は高気圧に覆われて暑い夏になりやすい傾向があるとされる。負: 逆で、フィリピン周辺の対流が不活発、日本は冷夏・多雨になりやすい傾向。"),
    "SRP": dict(label="SRP（シルクロードパターン・簡易版）", var="v200", unit="m/s", boxes=[(40, 45, 100, 110, 1.0)],
                season="夏（6〜8月）に意味が大きい", simple="Lu ら（2002）の1点（42.5°N・105°E）の200hPa南北風を、周辺（40–45°N・100–110°E）の平均で近似。Yasui and Watanabe（2010）の EOF 版ではない",
                note="ユーラシア大陸上空のアジアジェットに沿う波列（シルクロードパターン）の位相を表す。正: この付近の200hPaの南北風が南風側（北向き）に偏る。波列に沿って東アジア〜日本付近の高気圧・低気圧の並びが変わり、夏の気温・降水と関係するとされるが、正負と日本の天候の対応はここでは断定しない。"),
    "IOD": dict(label="IOD（インド洋ダイポールモード・DMI）", var="sst", unit="℃", boxes=[(-10, 10, 50, 70, 1.0), (-10, 0, 90, 110, -1.0)],
                season="夏〜秋（6〜11月）に意味が大きい", simple="Saji ら（1999）の定義どおり（基準はこのサイトのモデル気候値）",
                note="正（プラスの IOD）: インド洋の西部（50–70°E・10°S–10°N）が暖かく、東部（90–110°E・10°S–0°）が冷たい。目安は ±0.4℃。夏〜秋の日本の天候やアフリカ東部・豪州の降水と関係するとされる。"),
    "IOBM": dict(label="インド洋全域の水温", var="sst", unit="℃", boxes=[(-20, 20, 40, 100, 1.0)],
                 season="通年（夏の日本の暑さに効くとされる）", simple="領域は目安（公式の定義ではない）",
                 note="インド洋（20°S–20°N・40–100°E）の海面水温偏差の平均。正のとき、梅雨明け後の日本付近で高気圧が強まる傾向があるとされる。"),
}
# 指数の変数 → (CFS月平均の変数名, C3S の変数名)
VAR_SRC = {"z500": ("z500", "geopotential"), "sst": ("pot5", "sea_surface_temperature"), "v200": ("psi200", "v_component_of_wind"),
           "msl": (None, "mean_sea_level_pressure")}
# C3S 系列: (ファイル接頭辞, ハインドキャスト期間)
C3S_SERIES = {"cps4": ("jma_s4", "1993-2020"), "ecmwf": ("ecmwf_s51", "1993-2016")}


def psi_to_v(psi, lat, lon):
    """流線関数 ψ[..., 緯, 経]（単位 10⁶ m²/s）から南北風 v=(1/(a cosφ))∂ψ/∂λ（m/s）を、東西の中心差分で求める（経度は周期）。"""
    a = 6.371e6
    dl = np.deg2rad(float(lon[1] - lon[0]))
    cosp = np.cos(np.deg2rad(np.asarray(lat, dtype="float64")))[:, None]
    d = (np.roll(psi, -1, axis=-1) - np.roll(psi, 1, axis=-1)).astype("float64") * 1e6
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(cosp > 1e-6, d / (2 * dl * a * cosp), np.nan)


def point_values(z, lat, lon, pts):
    """z[..., 緯, 経] から、各点（最寄りの格子）の値を [..., 点数] で返す。"""
    out = []
    for (la, lo, _) in pts:
        i = int(np.argmin(np.abs(lat - la)))
        j = int(np.argmin(np.abs(lon - (lo % 360))))
        out.append(z[..., i, j])
    return np.stack(out, axis=-1)


def box_mean(z, lat, lon, box):
    """z[..., 緯, 経] の領域（lat0, lat1, lon0, lon1, 重み）の面積平均（cos緯度の重み・欠測の格子は除く）。経度は 0〜360 の東経。"""
    la0, la1, lo0, lo1 = box[:4]
    lon360 = np.asarray(lon) % 360
    jl = np.where((lat >= min(la0, la1)) & (lat <= max(la0, la1)))[0]
    jm = np.where((lon360 >= lo0) & (lon360 <= lo1))[0] if lo0 <= lo1 else np.where((lon360 >= lo0) | (lon360 <= lo1))[0]
    if len(jl) == 0 or len(jm) == 0:
        raise ValueError(f"領域に格子がない: {box}")
    sub = z[..., jl[:, None], jm[None, :]].astype("float64")
    w = np.cos(np.deg2rad(np.asarray(lat)[jl]))[:, None] * np.ones((1, len(jm)))
    ok = np.isfinite(sub)
    num = np.where(ok, sub * w, 0.0).sum(axis=(-2, -1))
    den = np.where(ok, w, 0.0).sum(axis=(-2, -1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, num / den, np.nan)


def components(spec):
    """指数の部品（点・領域）のリスト。重みは各部品の最後の要素。"""
    return [("pt",) + tuple(p) for p in spec.get("pts", [])] + [("box",) + tuple(b) for b in spec.get("boxes", [])]


def component_values(z, lat, lon, spec):
    """z[..., 緯, 経] → 指数の部品ごとの値 [..., 部品数]（点は最寄りの格子・領域は面積平均）。"""
    out = []
    for c in components(spec):
        if c[0] == "pt":
            out.append(point_values(z, lat, lon, [c[1:]])[..., 0])
        else:
            out.append(box_mean(z, lat, lon, c[1:]))
    return np.stack(out, axis=-1)


def combine(vals, pts):
    """部品の値 [..., 部品数] → 指数 [...]（重み付きの和。重みは各要素の最後。線形なので、気候値を引く前後で同じ）。"""
    w = np.array([p[-1] for p in pts])
    return (vals * w).sum(axis=-1)


def index_stats(name, clim_samples, members, off):
    """指数 name について。clim_samples[サンプル, 部品]（期間平均済み）・members[メンバー, 部品]・off[サンプル]。戻り値: dict(fc, members, sd, z, pct)。
    初期日のずれは、サンプルごとに回帰で補正してから気候値の平均・標準偏差を作る。"""
    comps = components(INDICES[name])
    xa, _ = clim.adjust_offset(clim_samples, off)
    idx = combine(xa, comps)
    fc = combine(members, comps) - float(np.nanmean(idx))
    sd = float(np.nanstd(idx, ddof=1))
    mean_fc = float(np.nanmean(fc))
    dec = 1 if INDICES[name]["unit"] == "gpm" else 2                  # gpm は小数1桁・℃・m/s・hPa は2桁
    return dict(fc=round(mean_fc, dec), members=[round(float(v), dec) for v in fc], sd=round(sd, dec if sd >= 0.1 else 3),
                z=round(mean_fc / sd, 2) if sd > 0 else None, pct=round(float(((idx - np.nanmean(idx)) < mean_fc).mean() * 100)))


def _vars_needed(series):
    """系列で作れる指数の変数。CFS 週平均には海面水温が無い。"""
    return ["z500", "v200"] if series == "cfs_week" else ["z500", "sst", "v200", "msl"]


def run_cfs_month(init):
    x, off, yr, lat, lon = clim.load_samples(init, range(2019, 2026), 15)
    z = np.load(os.path.join(clim.CF_DIR, f"{init}.npz"))["arr"]
    z = z[[m for m in range(z.shape[0]) if not np.isnan(z[m]).all()]]
    out = {}
    for var in [v for v in _vars_needed("cfs_month") if v not in ("v200", "msl")]:           # v200（流線関数から）・msl（別ファイル）は下で追加
        vi = clim.VARS.index(VAR_SRC[var][0])
        out[var] = {p: (charts.period_label(init, leads), x[:, leads, vi].mean(axis=1), z[:, leads, vi].mean(axis=1), off, lat, lon)
                    for p, leads in charts.PERIODS.items()}
    out["v200"] = _cfs_month_v200(init)
    if os.path.exists(os.path.join(MSL_DIR, f"{init}.npz")):                       # 海面気圧は fetch_msl.py で取得済みのときだけ
        out["msl"] = _cfs_month_msl(init)
    return out


MSL_DIR = os.path.join(clim.DATA, "cfs_msl")


def _cfs_month_msl(init):
    """CFS 月平均の海面気圧（data/cfs_msl。fetch_msl.py）。気候値は clim.load_samples と同じ作り方（同じ月の初期日・2019–2025・前後15日）。"""
    t = dt.datetime.strptime(init, "%Y%m%d").date()
    xs, offs, lat, lon = [], [], None, None
    for y in range(2019, 2026):
        anchor = dt.date(y, t.month, min(t.day, 28)) + dt.timedelta(days=max(t.day - 28, 0))
        for d in range(-15, 16):
            day = anchor + dt.timedelta(days=d)
            p = os.path.join(MSL_DIR, day.strftime("%Y%m%d") + ".npz")
            if day.month != t.month or not os.path.exists(p):
                continue
            z = np.load(p)
            lat, lon = z["lat"], z["lon"]
            for m in range(z["arr"].shape[0]):
                if not np.isnan(z["arr"][m]).all():
                    xs.append(z["arr"][m])
                    offs.append(d)
    x, off = np.stack(xs).astype("float32"), np.array(offs, float)
    zz = np.load(os.path.join(MSL_DIR, f"{init}.npz"))["arr"]
    zz = zz[[m for m in range(zz.shape[0]) if not np.isnan(zz[m]).all()]]
    return {p: (charts.period_label(init, leads), x[:, leads].mean(axis=1), zz[:, leads].mean(axis=1), off, lat, lon) for p, leads in charts.PERIODS.items()}


def _cfs_month_v200(init):
    """CFS 月平均の 200hPa 南北風（力学診断の流線関数から）。"""
    import dyn
    import fetch_dyn
    x, off, yr, lat, lon = dyn.load_samples(init, range(2019, 2026), 15)
    z = np.load(os.path.join(fetch_dyn.OUT_DIR, f"{init}.npz"))["arr"]
    z = dyn._fix_convention(z[[m for m in range(z.shape[0]) if not np.isnan(z[m]).all()]], lat)
    vi = fetch_dyn.NAMES.index("psi200")
    return {p: (charts.period_label(init, leads), psi_to_v(x[:, leads, vi].mean(axis=1), lat, lon), psi_to_v(z[:, leads, vi].mean(axis=1), lat, lon), off, lat, lon)
            for p, leads in charts.PERIODS.items()}


def run_cfs_week(init):
    x, off, yr, lat, lon = weekly.load_daily(init, range(2019, 2026), 7)
    z = np.load(os.path.join(weekly.DAILY, f"{init}.npz"))["arr"]
    z = z[[m for m in range(z.shape[0]) if not np.isnan(z[m]).all()]]
    zi = weekly.VARS.index("z500")
    return {"z500": {p: (weekly.span_label(init, span), x[:, span[0] - 1:span[1], zi].mean(axis=1), z[:, span[0] - 1:span[1], zi].mean(axis=1), off, lat, lon)
                     for p, span in weekly.WEEKS.items()},
            "v200": _cfs_week_v200(init)}


def _cfs_week_v200(init):
    """CFS 週平均の 200hPa 南北風（日別の力学診断の流線関数から）。"""
    import weekly_dyn
    x, off, yr, lat, lon = weekly_dyn.load_daily(init, range(2019, 2026), 7)
    z = np.load(os.path.join(weekly_dyn.DIR, f"{init}.npz"))["arr"]
    z = z[[m for m in range(z.shape[0]) if not np.isnan(z[m]).all()]]
    vi = weekly_dyn.NAMES.index("psi200")
    return {p: (weekly.span_label(init, span), psi_to_v(x[:, span[0] - 1:span[1], vi].mean(axis=1), lat, lon),
                psi_to_v(z[:, span[0] - 1:span[1], vi].mean(axis=1), lat, lon), off, lat, lon) for p, span in weekly.WEEKS.items()}


def run_c3s(series, init):
    """CPS4・ECMWF SEAS5（C3S）。予報は基準日（月初）の1つ。気候値はハインドキャスト（全年×全メンバー）。"""
    import cps4
    import cps4_dyn
    prefix, hind = C3S_SERIES[series]
    month = int(init[4:6])
    periods = cps4.make_periods(month)
    out = {}
    for var in _vars_needed(series):
        name = VAR_SRC[var][1]
        if var == "msl":                                              # 海面気圧（fetch_c3s.py --msl で取得済みのときだけ）
            pf = os.path.join(cps4.C3S, f"{prefix}_{name}_monthly_mean_{init[:4]}-{month:02d}_L1-6.grib")
            ph = os.path.join(cps4.C3S, f"{prefix}_{name}_monthly_mean_{hind}-{month:02d}_L1-6.grib")
            if not (os.path.exists(pf) and os.path.exists(ph)):
                continue
            F, lat, lon = cps4.load(pf, month)
            H, _, _ = cps4.load(ph, month)
            F, H = F[0] / 100.0, H / 100.0                              # Pa → hPa
        elif var == "v200":                                             # 200hPa の南北風（850・200hPa の風のファイルから）
            gp = lambda yrs: os.path.join(cps4.C3S, f"{prefix}_{name}_monthly_mean_{yrs}_p850-200-{month:02d}_L1-6.grib")
            Fd, lat, lon = cps4_dyn.load_levels(gp(init[:4]), month, (200,))
            Hd, _, _ = cps4_dyn.load_levels(gp(hind), month, (200,))
            F, H = Fd[200][0], Hd[200]
        else:
            conv = cps4.VARS[name][1]
            F, lat, lon = cps4.load(os.path.join(cps4.C3S, f"{prefix}_{name}_monthly_mean_{init[:4]}-{month:02d}_L1-6.grib"), month)
            H, _, _ = cps4.load(os.path.join(cps4.C3S, f"{prefix}_{name}_monthly_mean_{hind}-{month:02d}_L1-6.grib"), month)
            F, H = conv(F[0]), conv(H)
        res = {}
        for p in ("L1", "L2", "L3", "L4", "L2-4"):
            leads, label = periods[p]
            h = cps4.period_fields(H, leads).reshape(-1, *F.shape[2:])
            res[p] = (label, h, cps4.period_fields(F, leads), np.zeros(h.shape[0]), lat, lon)
        out[var] = res
    return out


def build(series, init):
    res = {"cfs_month": run_cfs_month, "cfs_week": run_cfs_week}.get(series)
    res = res(init) if res else run_c3s(series, init)
    out = {"series": series, "init": init, "generated": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "indices": {}}
    for k, d in INDICES.items():
        if d["var"] not in res:
            continue                                                  # この系列では作れない指数（週平均の海面水温）
        ent = dict(label=d["label"], note=d["note"], unit=d["unit"], season=d["season"], simple=d["simple"],
                   points=[dict(lat=p[0], lon=p[1], w=p[2]) for p in d.get("pts", [])],
                   boxes=[dict(lat0=b[0], lat1=b[1], lon0=b[2], lon1=b[3], w=b[4]) for b in d.get("boxes", [])], periods={})
        for p, (label, xs, zs, off, lat, lon) in res[d["var"]].items():
            st = index_stats(k, component_values(xs, lat, lon, d), component_values(zs, lat, lon, d), off)
            st["label"] = label
            ent["periods"][p] = st
        out["indices"][k] = ent
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="+", required=True, choices=["cfs_month", "cfs_week", "cps4", "ecmwf"])
    ap.add_argument("--init", required=True)
    a = ap.parse_args()
    for sid in a.series:
        d = build(sid, a.init)
        path = os.path.join(charts.OUT, f"telecon_{sid}_{a.init}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print(f"{sid} {a.init}: テレコネクション指数 {list(d['indices'])} → {os.path.basename(path)}", flush=True)


if __name__ == "__main__":
    main()
