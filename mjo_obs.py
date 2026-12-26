"""MJO の実況（観測）の位相図。気象庁（東京気候センター TCC）が公開している RMM1・RMM2 の CSV を取得して、位相図と直近の表を作る。

データ: https://www.data.jma.go.jp/tcc/data/products/clisys/mjo/figs/olr0-sst1_1991-2021/rmm8.csv
  列: year, month, day, RMM1, RMM2, phase, lon, amp, amp**2（1992年〜・OLR+850hPa東西風+200hPa東西風）。大気は JRA-3Q・OLR は NOAA（気象庁の解説による）。
  気象庁の指数（1991-2021年基準・ENSO の成分を除去・EOF は WH04 から回転）で、Wheeler and Hendon（2004）の公式の RMM（豪気象局）とは少し違う。
**2026-12-26 ユーザー決定で公開サイトにも載せる**（出典・加工の旨を図と画面に表示。もとは気象庁の公式情報としてローカルのみ・画面のリンクは <!--JMA--> で囲み、build_site.py が公開版から除く）**。
出力: data/mjo/jma_rmm8_olr.csv（取得したもの）・output/mjo_obs_jma.png（位相図）・output/mjo_obs_jma.json（直近の表）
使い方: python mjo_obs.py [--days 40]
"""
import argparse
import csv
import datetime as dt
import io
import json
import os
import socket
import urllib.request

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
URL = "https://www.data.jma.go.jp/tcc/data/products/clisys/mjo/figs/olr0-sst1_1991-2021/rmm8.csv"
CSV_PATH = os.path.join(ROOT, "data", "mjo", "jma_rmm8_olr.csv")
OUT = os.path.join(ROOT, "output")
plt.rcParams["font.family"] = ["Hiragino Sans", "Arial Unicode MS", "sans-serif"]
# 位相ごとの対流活発域（Wheeler and Hendon 2004 の一般的な説明）
REGION = {1: "西半球・アフリカ", 2: "インド洋", 3: "インド洋", 4: "海洋大陸", 5: "海洋大陸", 6: "西太平洋", 7: "西太平洋", 8: "西半球・アフリカ"}
CREDIT = ("気象庁（東京気候センター）の RMM 指数（OLR+850・200hPa東西風・JRA-3Q／OLR は NOAA）を加工して作成。気象庁の公式の図ではありません。"
          "1991-2021年基準・ENSO 成分を除去。")


def fetch(path=CSV_PATH, timeout=30):
    """CSV を取得して保存する（一時ファイル経由）。失敗したら例外。"""
    socket.setdefaulttimeout(timeout)
    raw = urllib.request.urlopen(URL, timeout=timeout).read()
    text = raw.decode("utf-8")
    if "RMM1" not in text.splitlines()[0]:
        raise RuntimeError("想定外の CSV（見出し行が違う）")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)
    return path


def read_rows(path=CSV_PATH):
    """CSV → [(日付, RMM1, RMM2, phase, amp)]。欠測（9.99 など）の行は除く。"""
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.reader(f):
            if not r or r[0].lstrip().startswith("#"):
                continue
            try:
                y, m, d = int(r[0]), int(r[1]), int(r[2])
                r1, r2, ph, amp = float(r[3]), float(r[4]), int(float(r[5])), float(r[7])
            except (ValueError, IndexError):
                continue
            if abs(r1) > 9 or abs(r2) > 9:                                   # 欠測値（9.99999・999.9 など）。RMM が9を超えることはない
                continue
            rows.append((dt.date(y, m, d), r1, r2, ph, amp))
    return rows


def draw(rows, days, out_png):
    """位相図: 直近 days 日の軌跡（新しいほど濃い）・半径1の円（これより内側は MJO が不明瞭）・8位相の区切り。"""
    last = rows[-days:]
    fig, ax = plt.subplots(figsize=(7.2, 7.4))
    lim = max(3.0, float(np.ceil(max(abs(np.array([[r[1], r[2]] for r in last])).max() * 1.15, 3.0))))
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    th = np.linspace(0, 2 * np.pi, 200)
    ax.fill(np.cos(th), np.sin(th), color="#e6e6e6", zorder=0)
    for k in range(8):                                                      # 位相の区切り（45°ごと。位相1は 180°〜225°）
        a = np.deg2rad(k * 45)
        ax.plot([np.cos(a), lim * np.cos(a)], [np.sin(a), lim * np.sin(a)], color="#888888", lw=0.8, zorder=1)
    for ph, ang in zip(range(1, 9), (202.5, 247.5, 292.5, 337.5, 22.5, 67.5, 112.5, 157.5)):         # 位相の番号と地域名
        a = np.deg2rad(ang)
        ax.text(0.86 * lim * np.cos(a), 0.86 * lim * np.sin(a), f"{ph}\n{REGION[ph]}", ha="center", va="center", fontsize=9, color="#333333")
    ax.axhline(0, color="#555555", lw=0.6)
    ax.axvline(0, color="#555555", lw=0.6)
    xs, ys = np.array([r[1] for r in last]), np.array([r[2] for r in last])
    cm = plt.get_cmap("plasma_r")
    for i in range(len(last) - 1):
        ax.plot(xs[i:i + 2], ys[i:i + 2], color=cm(0.15 + 0.8 * i / max(len(last) - 2, 1)), lw=1.8, zorder=3)
    ax.scatter(xs, ys, c=np.linspace(0.15, 0.95, len(last)), cmap="plasma_r", s=14, zorder=4)
    for i, r in enumerate(last):
        if i % 5 == 0 or i == len(last) - 1:
            ax.annotate(f"{r[0].month}/{r[0].day}", (xs[i], ys[i]), textcoords="offset points", xytext=(4, 4), fontsize=7.5, zorder=5)
    ax.scatter([xs[-1]], [ys[-1]], s=60, facecolor="none", edgecolor="black", lw=1.6, zorder=6)
    ax.set_xlabel("RMM1")
    ax.set_ylabel("RMM2")
    r = last[-1]
    state = f"位相{r[3]}（{REGION[r[3]]}）・振幅 {r[4]:.2f}" if r[4] >= 1.0 else f"振幅 {r[4]:.2f}（1未満: MJO は不明瞭）"
    ax.set_title(f"MJO の位相図（実況）　{r[0].year}年{r[0].month}月{r[0].day}日　{state}", fontsize=11.5)
    fig.text(0.01, 0.01, CREDIT + "\n反時計回りに進むとき、MJO は東へ進んでいる。円の外側ほど MJO が明瞭。", fontsize=7, color="#444444", va="bottom", ha="left", wrap=True)
    fig.subplots_adjust(bottom=0.1)
    fig.savefig(out_png, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=40)
    ap.add_argument("--no-fetch", action="store_true", help="取得済みの CSV を使う")
    ap.add_argument("--soft", action="store_true", help="取得に失敗しても、取得済みの CSV があればそれで作り、終了コード0で終わる（パイプラインを止めない）")
    a = ap.parse_args()
    if not a.no_fetch or not os.path.exists(CSV_PATH):
        try:
            print("取得:", fetch(), flush=True)
        except Exception as e:
            if not (a.soft and os.path.exists(CSV_PATH)):
                raise
            print(f"取得に失敗（取得済みの CSV を使う）: {e}", flush=True)
    rows = read_rows()
    os.makedirs(OUT, exist_ok=True)
    png = os.path.join(OUT, "mjo_obs_jma.png")
    draw(rows, a.days, png)
    tab = [dict(date=r[0].isoformat(), rmm1=round(r[1], 3), rmm2=round(r[2], 3), phase=r[3], amp=round(r[4], 3)) for r in rows[-20:]]
    with open(os.path.join(OUT, "mjo_obs_jma.json"), "w", encoding="utf-8") as f:
        json.dump(dict(generated=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), last=rows[-1][0].isoformat(), image="mjo_obs_jma.png",
                       source="気象庁（東京気候センター）", credit=CREDIT, rows=tab[::-1], region=REGION), f, ensure_ascii=False, indent=1)
    print(f"{rows[-1][0]} までの {len(rows)} 日 → {os.path.relpath(png, ROOT)}", flush=True)


if __name__ == "__main__":
    main()
