// MJO の位相図（実況）ページ。output/mjo_obs_jma.json（mjo_obs.py）を読んで、図と直近の表を出す。ローカル専用（公開サイトには載せない）。
"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

async function main() {
  let imgdir = "../output/";
  try { const m = await (await fetch("manifest.json", { cache: "no-store" })).json(); if (m.imgdir) imgdir = m.imgdir; } catch (e) { /* 既定のまま */ }
  let d;
  try { d = await (await fetch(imgdir + "mjo_obs_jma.json", { cache: "no-store" })).json(); } catch (e) { $("state").textContent = "データを読めません（python mjo_obs.py を実行してください）。"; return; }
  $("updated").textContent = `最新の日付: ${d.last}（取得: ${d.generated}）`;
  $("img").src = imgdir + d.image + "?v=" + encodeURIComponent(d.generated);
  const r = d.rows[0];
  $("state").textContent = r.amp >= 1 ? `${r.date}: 位相${r.phase}（${d.region[r.phase]}で対流が活発）・振幅 ${r.amp.toFixed(2)}` : `${r.date}: 振幅 ${r.amp.toFixed(2)}（1未満のため MJO は不明瞭）`;
  fcst(imgdir);
  const body = $("tbl").querySelector("tbody");
  for (const x of d.rows) {
    const tr = el("tr", x.amp >= 1 ? "cur" : null);
    tr.append(el("td", "lab", x.date), el("td", null, x.rmm1.toFixed(2)), el("td", null, x.rmm2.toFixed(2)), el("td", null, String(x.phase)),
      el("td", null, x.amp >= 1 ? d.region[x.phase] : "（不明瞭）"), el("td", null, x.amp.toFixed(2)));
    body.appendChild(tr);
  }
}

// 予測（mjo_fcst.py が出力する mjo_fcst_cfs_latest.json）
async function fcst(imgdir) {
  let d;
  try { d = await (await fetch(imgdir + "mjo_fcst_cfs_latest.json", { cache: "no-store" })).json(); } catch (e) { $("fstate").textContent = "予測がありません（python mjo_fcst.py --target 初期日 を実行してください）。"; return; }
  $("fimg").src = imgdir + d.image + "?v=" + encodeURIComponent(d.generated);
  const t = d.init;
  $("fstate").textContent = `${t.slice(0, 4)}年${+t.slice(4, 6)}月${+t.slice(6)}日 00Z 初期値・${d.members}メンバー（作成: ${d.generated}）`;
  const body = $("ftbl").querySelector("tbody");
  for (const x of d.rows.filter((r) => r.lead % 5 === 0 || r.lead === d.rows.length - 1)) {
    const tr = el("tr", x.amp >= 1 ? "cur" : null);
    tr.append(el("td", "lab", x.date), el("td", null, `${x.lead}日`), el("td", null, x.rmm1.toFixed(2)), el("td", null, x.rmm2.toFixed(2)), el("td", null, String(x.phase)),
      el("td", null, x.amp >= 1 ? d.region[x.phase] : "（不明瞭）"), el("td", null, x.amp.toFixed(2)), el("td", null, x.spread.toFixed(2)));
    body.appendChild(tr);
  }
}

main();
