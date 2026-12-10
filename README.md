# long_range_charts（1か月以上の長期予報用 天気図）

詳しくは [long-range-charts.md](long-range-charts.md) を参照。**初心者向けの解説（図の読み方・データの入手・統計の作り方・精度）は [GUIDE.md](GUIDE.md)**（公開サイトの「使い方ガイド」と同じ内容）。**画面の操作方法は [MANUAL.md](MANUAL.md)**（公開サイトの「操作マニュアル」と同じ内容）。
**データの出典・ライセンスと、図に表示する文言は [NOTICE.md](NOTICE.md) を参照**（公開前に必ず確認）。

## 目的
**1か月予報・3か月予報・暖候期/寒候期予報**など、**1か月以上先**の見通しの判断に使う図（アンサンブル/季節予報の週平均・月平均・3か月平均の**平年偏差**と**確率**、海面水温・循環指標）を作る。
週間〜2週間（〜15日先）の図は別プロジェクト [week_forecast_charts](../week_forecast_charts/)（旧名 week_to_season_charts から2026-11-14に名称変更済み。GitHubのリポジトリ名・公開サイトも新名で、旧URLは404）で扱う。**このプロジェクトは 2026-11-14 に、そこから長期予報の部分を分離して始めた。**

## 週間〜2週間の図との違い
| 項目 | week_forecast_charts（〜15日） | long_range_charts（1か月〜） |
|---|---|---|
| 予測の性格 | 初期値の影響が強い（天気の予報） | 初期値の影響は薄れ、**海面水温・大気の大規模パターンの持続性**が効く（統計的な傾向） |
| 平年偏差の基準 | 再解析の平年値でもおおむね可 | **モデル自身の気候値（過去予報=ハインドキャスト）からの偏差**が必須（モデルのバイアスが信号より大きいことがある） |
| 見せ方 | 平均・スパゲッティ・確率 | 週平均/月平均/3か月平均の偏差・**三分位（高い/平年並/低い）確率**・SST・循環指標 |
| 注意 | 天気図としても読める | 「その期間の平均的な傾向」のみ。個々の日の天気は読めない |

## 作る図の候補（詳細は [CHARTS.md](CHARTS.md)）
1. 週平均（第1〜4週）の平年偏差：500hPa高度・850hPa気温・降水
2. 月平均・3か月平均の偏差と三分位確率：気温・降水
3. 海面水温偏差（エルニーニョ/ラニーニャ、NINO3.4 の予測）
4. 循環指標：AO・NAO・PNA・MJO・ブロッキング・極渦
5. 気象庁の公式の長期予報（1か月・3か月・暖寒候期）との**併記**（参考。公式情報は JMA MCP から出典つきで）

## ドキュメント一覧
| ファイル | 内容 |
|---|---|
| [README.md](README.md) | 概要（このファイル） |
| [CLAUDE.md](CLAUDE.md) | Claude Code 向け作業ルール・守ること |
| [DESIGN.md](DESIGN.md) | 設計方針・構成・処理の流れ |
| [CHARTS.md](CHARTS.md) | 図種カタログ（目的・要素・読み方・注意） |
| [DATA_SOURCES.md](DATA_SOURCES.md) | データ源（NOAA CFS ほか）・利用条件・気候値の扱い |
| [PLAN.md](PLAN.md) | フェーズ計画・未決事項・決定事項・進捗 |
| [long-range-charts.md](long-range-charts.md) | マニュアル（pc_docs/manuals/automation/ と同内容） |

## 状況
2026-11-14 新規作成（week_forecast_charts から分離）。Phase 0〜5（データ取得・気候値・作図・観測照合と校正・閲覧画面・自動実行と公開）は完了し、運用中（2026-11-17 から）。

- **公開サイト**: https://masauehr.github.io/long_range_charts/ （NOAA CFSv2・JMA/MRI-CPS4・ECMWF SEAS5 の図。最新6初期日・約490MB。`python build_site.py --keep 6 --publish` で更新。気象庁の公式情報の引用だけは載せない）
- **ローカル版**: プロジェクト直下で `python -m http.server 8793 --bind 127.0.0.1` → http://127.0.0.1:8793/web/ （図を更新した後だけ先に `python make_web.py`。`pipeline.py` 経由なら自動。出典・ライセンスは [NOTICE.md](NOTICE.md)）
- **自動実行は Mac の launchd**（GitHub Actions・cron-job.org は使わない）。`launchd/` に plist 2本（`~/Library/LaunchAgents/` に登録済み）:

  | ジョブ | 実行 | 内容 |
  |---|---|---|
  | `com.masahiro.long_range_charts_cfs` | 毎週金曜 10:00 | NOAA CFSv2 の取得 → 作図 → 公開サイトの更新（`pipeline.py`） |
  | `com.masahiro.long_range_charts_cps4` | 毎月11日 18:00 | JMA CPS4・ECMWF（C3S）の取得 → 作図 → 公開（`pipeline.py --cps4`） |

  どちらも `caffeinate -i` 付き。公開は Mac の `build_site.py --publish` が `gh-pages` へ直接push する。取得に数十分〜数時間かかり `data/` が約25GBあるため、外部から起動する方式に向かない。結果は `logs/last_run.json`・`logs/pipeline_YYYYMMDD.log`。
- 気象庁の公式予報ではない。個々の日の天気は読めず、期間平均の傾向のみ。
