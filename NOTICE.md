# NOTICE — データの出典・ライセンスと、図に表示する文言

このプロジェクトは、公開されている気象データを加工して図を作る。データ源ごとの条件と、図・画面・文書に表示する文言をここにまとめる。
**2026-11-14 時点で公開情報から整理したもので、法的助言ではない。** 「未確認」は実際に読めていない・確認できていない事項。公開（Phase 5）の前に、必ず「公開前チェックリスト」と「未確認事項」を見直すこと。

## データ源ごとの条件と表示文言

### 1. NOAA/NCEP CFSv2（AWS `noaa-cfs-pds`）
- 条件: 米政府のデータで自由に使える。NOAA の推奨・提携を示唆しないこと。
- このプロジェクトでの使い方: 月平均・日別（6時間毎）から2m気温・降水・Z500・海洋水温を取り出し、2.5° に補間し、偏差・三分位確率に加工。
- 図に表示する文言: **「NOAA/NCEP CFSv2 を加工して作成（NOAAの推奨を示すものではない）。」**（`charts.render` が既定で表示）

### 2. NCEP/NCAR 再解析（NOAA PSL）
- 条件: NOAA PSL のデータ。利用時に出典を示す（PSL の通例の謝辞）。
- 使い方: **観測の代わり**としての検証（`verify.py`）と、気象庁の平年との基準差の見積もり（`baseline_offset.py`）。図そのものには出さない。
- 文書・論文等に書く文言（PSL の通例。正確な文言は PSL のページで確認）:
  「NCEP Reanalysis data provided by the NOAA Physical Sciences Laboratory (PSL), Boulder, Colorado, USA, from their website at https://psl.noaa.gov」／Kalnay et al., 1996, Bull. Amer. Meteor. Soc.

### 2b. GPCP・ERSSTv5・NCEP/NCAR 日別/月平均（検証用の観測。2026-11-14 追加）
- 使い方: 降水・Z500・海面水温の観測照合（`verify_cps4.py`・`verify_cfs_vars.py`）。**図そのものには出さず**、図の下端に「観測（GPCPの降水 など）との照合」と書くだけ。
- 配信: NOAA PSL（`downloads.psl.noaa.gov`）。GPCP v2.3 月平均降水（Adler et al., 2018, Atmosphere）、NOAA ERSST v5（Huang et al., 2017, J. Climate）、NCEP/NCAR 再解析（Kalnay et al., 1996）。いずれも NOAA PSL の「データ提供元の謝辞」を文書・論文等に付ける（正確な表記は各データのページで確認）。
- 注意: 降水の週平均の観測には、NCEP/NCAR **再解析の降水（モデル由来で精度が低い）**を使っている。Z500 は CFS と同じ NCEP 系の再解析で、**週1の技能（ACC 0.95）は観測と予報が近い系統のため過大に出ている可能性がある**。

### 3. Copernicus C3S（ECMWF 運営）経由の JMA/MRI-CPS4
- 提供: Copernicus Climate Change Service (C3S) の `seasonal-monthly-single-levels`・`seasonal-monthly-pressure-levels`（`originating_centre=jma`・`system=4`）。データセット DOI: **10.24381/cds.68dd14c3**。
- ライセンス（CDS の表示）: **CC-BY** と **Additional licence to use non European contributions (rev. 1)**。データセットごとに CDS 画面で同意が必要（同意済み）。
- 追加ライセンスの要旨（公開ページの記載）: C3S 季節予報マルチシステムのデータは**制限なく利用・再配布できる**。公表物ではデータの**原典を適切に明記**する。**提供センター（JMA 等）はサービスの継続や内容の品質を保証せず、利用に伴う問題に責任を負わない**。
- 図に表示する文言（`cps4.py` が表示）:
  - 「Contains modified Copernicus Climate Change Service information 2026. Neither the European Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains.」（Copernicus の標準的な表示文言。年は取得・加工した年に更新する）
  - 「JMA/MRI-CPS4 は気象庁が C3S に提供したデータで、提供元は品質・継続性を保証せず責任を負わない（C3S追加ライセンス）。データセット DOI: 10.24381/cds.68dd14c3。」
  - 「JMA/MRI-CPS4（Copernicus C3S 経由）を加工して作成。気象庁・C3Sの推奨を示すものではない。」
- 注意: 気象庁が直接配信するデータではなく、C3S のライセンスの下で入手している。気象庁の公式の長期予報（高い/平年並/低い）とは定義も基準も違うので混同させない。

### 4. ECMWF オープンデータ（このプロジェクトでは未使用）
- 姉妹の `week_forecast_charts` で使用。CC BY 4.0 と ECMWF 利用規約。再配布・商用利用は**適切な出典表示**を条件に可能。CC BY 4.0 は**改変した旨の表示**を求める。
- このプロジェクトで使う場合は、ECMWF の利用規約で表示文言（copyright・出典・ライセンス・免責）を確認してから、図に反映する。
- **C3S 経由の ECMWF SEAS5（2026-11-19〜・`ecmwf_seas5.py`・`ecmwf_dyn.py`・ローカルのみ）**: 図の下端に Copernicus の標準表示（Contains modified … と ECMWF・EU の免責）と ECMWF SEAS5 の旨を入れている。**ライセンス本文を2026-11-19に確認した**（下記）。**2026-11-19 のユーザー決定で公開**（`build_site.py` の PUBLIC_SERIES に入れた）。
  - **確認した本文**: 「Licence to Use Copernicus Products」Version 1.2（2019年11月）= ECMWF 公式の Copernicus 製品の利用許諾（[PDF](https://object-store.os-api.cci2.ecmwf.int/cci2-prod-catalogue/licences/licence-to-use-copernicus-products/licence-to-use-copernicus-products_b4b9451f54cffa16ecef5c912c9cebd6979925a956e3fa677976e0cf198c2c18.pdf)）と、「Additional licence to use non European contributions (rev. 1)」（[e-CDS](https://ecds.ecmwf.int/licences/Additional-licence-to-use-non-European-contributions)）。データセットページのライセンス欄は「CC-BY licence」＋この追加ライセンス。
  - **利用許諾の要点（第4条）**: 無償・世界・非独占・永続。**目的を問わず（合法なら）複製・配布・公衆への伝達・翻案・改変・他データとの結合ができる**。派生物（図）の公開を禁じる条項は無い。
  - **表示の義務（第5条）**: ①Copernicus への明確で見える出典表示。②**改変・加工したものを含む公開物には『Contains modified Copernicus Climate Change Service information [年]』**（5.1.2）。③**欧州委員会も ECMWF もその利用について責任を負わない旨を明記**（5.1.3）。図の下端の `COPERNICUS_NOTE` はこの文言に沿っている。そのまま使うなら『Generated using Copernicus Climate Change Service information [年]』（5.1.1）。
  - **知的財産（第6条）**: Copernicus 製品の権利は EU に属する。自分が加工して作った新しいものの権利は作成者（6.3）。
  - **免責（第8・9条）**: 品質・継続性の保証なし、損害の責任なし。
  - **追加ライセンスの対象**: 「**非欧州の予報センター**（C3S へ現物拠出）のデータ」だけ。条件は、論文・報道発表など公の発信で**原出典を適切に表示する**ことと、提供センターは継続性・品質を保証せず責任を負わないこと。ECMWF は欧州（EU から委託を受けて Copernicus を運営）で、文言上は対象外と読める（ページに ECMWF・SEAS5 への直接の言及は無く、非欧州センターの一覧も無いので、これは**解釈**）。**JMA は対象**（ただし追加ライセンスも再配布・公開は制限しない。2026-11-17 の「JMA は公開しない」は規約上の制約ではなくユーザーの方針）。
  - **ECMWF 図の公開時にそろえること**: 図の下端の表示を消さない／公開サイトの HTML にも Copernicus・ECMWF の出典と免責を置く（対応済み: 取り除きをやめ、公開前チェックで ECMWF SEAS5 の出典・免責の文言の有無を検査する）／ECMWF・EU が推奨・後援しているかのような表示をしない（CDS 利用規約第5条）。**これは法的助言ではなく、公開された英文の規約を読んだ結果**。

### 5. 気象庁の公式予報・監視速報（JMA MCP 経由）
- 使い方: 1か月予報などの結果を**参考として併記**（`compare_jma.py`・`reference/*.json`）。
- 表示: **出典リンクを付ける**（グローバル CLAUDE.md の出典リンク表に従う）。気象庁の予報を加工・要約したときは、その旨を示す。当プロジェクトの図は気象庁の公式予報ではないと明記する。

## 共通のルール
- 配信元の推奨・提携を示唆しない。
- **加工した旨**を図に表示する（偏差・確率・補間・縮小を行っている）。
- 気象庁の公式予報と混同される表示にしない。定義（基準期間・確率の意味）が違うことを図や文書に明記する。
- **元の GRIB・再解析ファイルは公開しない**（再配布が許諾上可能でも、条件の確認を不要にするため）。公開するのは図・コード・文書だけ。`data/`・`output/` は git 除外のまま。
- API キー・`~/.cdsapirc` は公開しない（`.gitignore` 済み）。
- 表示年（Copernicus の文言）・ライセンスの版（revision）は、取得し直す・公開するときに確認し、変わっていれば更新する。

## 公開前チェックリスト（Phase 5・図を公開サイトに載せる前）
1. 載せる図の下端に、上の文言が入っている（CFS 系・CPS4 系それぞれ）。
2. 公開サイトの画面にも出典欄を設け、この NOTICE の要点と、気象庁の公式予報ではない旨を表示する。
3. 元データ（GRIB・再解析）をアップロードしていない。
4. 未確認事項（下）のうち、公開に関わるものを解消した（2026-11-17 時点: 追加ライセンス全文は確認済み。**表示文言を『Contains modified …』に直す**のが残り）。

## 未確認事項（2026-11-17 更新）
**確認できたこと（2026-11-17・原文 PDF を読んだ）**
- **C3S 追加ライセンス（Additional licence to use non European contributions, rev. 1）の全文**（1ページ・3項目）を確認した。
  - 「C3S 季節予報マルチシステムとして CDS に公開されている**全データは、制限なく利用・再配布してよい**」。
  - 非欧州の提供センター（JMA 等）のデータには次の3点が付く: ①**データの原典を、論文・出版物・報道発表などで適切に明記する**　②提供センターは**サービスの継続・品質・内容を保証しない**　③提供センターは**利用に伴う問題に責任を負わない**。
  - **派生物・商用利用・再配布を禁じる条項は無い**（全文が上の3点のみ）。→ 偏差・確率などの派生図を公開することは、このライセンス上は妨げられない。
  - 出典: https://ewds.climate.copernicus.eu/licences/Additional-licence-to-use-non-European-contributions （PDF 全文を読んだ）
- **Licence to Use Copernicus Products（v1.2・2019年11月）**の表示要件（第5条）を確認した。
  - 公衆に提供する際は**明確で見える表示**が必要。①そのまま使う場合: 『Generated using Copernicus Climate Change Service information [年]』（または同様の文）　②**改変・加工したものを含む場合**: 『**Contains modified** Copernicus Climate Change Service information [年]』（または同様の文）　③①②のいずれの場合も、**欧州委員会と ECMWF は利用について責任を負わない旨を明記**（第5.1.3条）。
  - 利用目的は合法であれば制限なし（複製・配布・公衆への伝達・改変・他データとの結合を含む。第4条）。改変して作った新しい成果物の知的財産は作成者に帰属（第6.3条）。ライセンスは違反時に終了され、**随時改訂されうる**（第10条）。
  - CDS 利用規約: ECMWF・EU が利用を後援・承認しているかのような**公の示唆をしない**（第5条）。
- **表示文言（2026-11-17 に修正済み）**: CPS4 の図は偏差・確率・縮小などの加工をしているので、②『Contains modified Copernicus Climate Change Service information 2026』を図の下端と公開サイトの出典欄に表示している（免責の第5.1.3条の文言も併記）。
- データセットの CDS 上のライセンス表示は CC-BY。CC BY 4.0 は**改変した旨の表示**を求めるので、②の『modified』表記はこれも満たす。

**まだ未確認**
- JMA から C3S への提供データの二次利用について不安が残る場合は、C3S のサポートへ「JMA/MRI-CPS4 から作った派生図（偏差・確率）を公開サイトに載せてよいか」と問い合わせるのが確実（上の全文では禁止の記載は無いが、法的助言ではない）。
- ライセンスは改訂されうる（Copernicus 側は第10条）。公開するときと、年が変わったときに版を再確認する。

## 更新履歴
| 日付 | 内容 |
|---|---|
| 2026-11-14 | 新規作成。NOAA CFSv2・NCEP/NCAR 再解析・C3S（JMA CPS4）・ECMWF オープンデータ・気象庁予報の条件と表示文言を整理 |
- 2026-11-17: C3S 追加ライセンス全文（3項目・派生物の禁止なし）と Licence to Use Copernicus Products v1.2 の表示要件を原文で確認。加工物は『Contains modified …』が適切と判明（表示文言の修正は未実施）
- 2026-11-17: **公開サイトを開設（NOAA CFSv2 の図だけ）**: https://masauehr.github.io/long_range_charts/ 。チェックリスト1〜3（図の下端の文言・画面の出典欄・元データを載せていない）を満たすことを確認。CPS4（C3S）は載せていない。
- 2026-11-17: **CPS4（C3S 経由の JMA/MRI-CPS4）も公開サイトに載せた**: https://masauehr.github.io/long_range_charts/ 。表示は『Contains modified Copernicus Climate Change Service information 2026』＋免責（第5.1.3条）＋JMA提供分の免責＋DOI。`build_site.py` が公開前に元データの混入と出典文言を確認する。公開の自動更新（launchd）を開始。
- 2026-11-17: **エルニーニョ監視（`enso.py`）を追加**: 観測は NOAA ERSSTv5（Huang et al. 2017・NOAA PSL。米政府データ・出典明記）、予測は JMA/MRI-CPS4（図に『Contains modified …』を表示）。**気象庁のエルニーニョ監視速報の要約（`reference/jma_elnino_*.json`）はローカルのみで、公開サイトには載せない**（載せる場合は、気象庁の利用規約に従った出典・加工の明記を確認してから）。
- 2026-11-17: **エルニーニョ監視のページを公開サイトに掲載**（観測=ERSSTv5・予測=CPS4。『Contains modified …』と免責を表示）。気象庁の監視速報の要約はローカルのみ（公開サイトに載せない）。地点の分布図・気候値の図もCFS・CPS4の加工物として同じ扱い。
- 2026-11-17: **力学診断（流線関数・速度ポテンシャル・OLR）を追加**: CFSv2（NOAA・米政府データ）の850・200hPaの風とOLR、CPS4（C3S 経由）の気圧面の風と `top_thermal_radiation`。いずれも加工物（風から流線関数等を算出・偏差・確率）で、図の出典・『Contains modified …』・免責の表示は既存の図と同じ。
- 2026-11-17: **【2026-11-19 に撤回済み】JMA/MRI-CPS4（C3S 経由）の図は公開サイトに載せない**（ユーザー決定。JMA のデータで描くものはローカル版のみ）。公開サイトは NOAA CFSv2 の図と、ERSSTv5 による観測の図だけ。NOTICE の C3S・Copernicus に関する記述は、ローカルで使う場合・将来載せる場合のもの。
- 2026-11-19: **上の「CPS4 は公開しない」を撤回し、JMA/MRI-CPS4 と ECMWF SEAS5（C3S 経由）を公開サイトに載せる**（ユーザー決定）。C3S のライセンス本文（Licence to Use Copernicus Products v1.2・Additional licence to use non European contributions rev.1）を確認済み。公開版の表示: 図の下端の『Contains modified …』・免責、ページの出典欄に JMA/MRI-CPS4・ECMWF SEAS5・Copernicus。**気象庁の公式情報（エルニーニョ監視速報の要約・公式値の引用）は引き続きローカルのみ**。
- 2026-11-17: **NOAA CFSv2 によるエルニーニョ予測・力学診断・テレコネクション指数を公開サイトに載せる**（いずれも NOAA の CFSv2・ERSSTv5・NCEP/NCAR 再解析から私たちが加工したもの。NOAA の推奨を示さない旨を表示）。JMA/MRI-CPS4（C3S 経由）で描くものは引き続きローカル版のみ。

- 2026-12-24: **MJO の実況（mjo_obs.py）**: 気象庁（東京気候センター）の RMM1・RMM2 を使うため、**気象庁の公式情報だが、**2026-12-26 のユーザー決定で公開サイトにも載せる**（もとはローカル専用だった）。画面・図には「気象庁（東京気候センター）の MJO 監視・加工して作成」とクレジット、Wheeler and Hendon (2004) を参考文献として表示。気象庁のページには MJO のデータ個別の利用条件の記載が見当たらない（未確認事項）。気象庁ホームページの一般の利用規約（出典の明記・加工した旨の表示）に従って載せている。

- 2026-12-26: **MJO の予測（mjo_fcst.py）**: NOAA/NCEP CFSv2 の予報と CFS 解析（CDAS）を加工して作成（NOAA の推奨を示すものではない）。気象庁の RMM に回帰して作ったパターンを使い、観測の線に気象庁の RMM を載せる。画面と同じく**公開**（出典・加工の旨を図に表示）。図の下端に、気象庁・NOAA・豪気象局いずれの公式の RMM・予報でもない簡易版であることを表示。
