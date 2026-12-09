# dbt × Agentic ML ハンズオン（製造業）

射出成形工場の架空の生データを、CoCo と dbt で整え、CoCo に不良ロットを予測するモデルを作らせるハンズオンです（約 3 時間）。
最初の実施は SCSK 製造チーム向け（2027 年 1 月以降、大阪）です。

## 対象者と前提

- 対象者: SI パートナーのエンジニア（Snowflake の基本操作の経験があること）
- 環境: 受講者ごとの Snowflake トライアルアカウント（Enterprise / AWS / Asia Pacific (Tokyo)）
- AI 機能の有効化: セルフサービスのトライアルは、クレジットカードを登録するまで AI 機能が無効です。
  このハンズオンでは、AI 機能が有効なトライアルを作る専用の登録リンクを講師が配布します。

## タイムテーブル（約 3 時間）

| パート | 内容 | 資材 | 時間 |
|---|---|---|---|
| 準備 | トライアル作成・Git 連携・セットアップ | `load.sql` / `setup.sql` | 15分 |
| 座学 | CoCo の拡張ポイント（AGENTS.md・Skills）、dbt Projects on Snowflake、Agentic ML | スライド | 10分 |
| Part 1 | CoCo と dbt で生データを整え、テストと特徴量テーブルを作る | `part1_dbt.ipynb`、`dbt_mfg/` | 60分 |
| 休憩 | | | 10分 |
| Part 2 | CoCo に不良ロットを予測するモデルを作らせ、未検査ロットを予測する | `part2_agentic_ml.ipynb` | 55分 |
| デモ | App Runtime で予測結果を現場向けの画面に出す（講師） | `demo/README.md` | 20分 |
| まとめ | 質疑、アンケート | | 10分 |

## 受講者の手順

1. トライアルアカウントを作り、ACCOUNTADMIN ロールでログインする
2. Workspaces で新しい SQL ファイルを作り、[load.sql](load.sql) の内容を貼り付けて「すべて実行」する
3. Workspaces の From Git repository で、このリポジトリを開く（API Integration は `MFG_HANDSON_GIT_INTEGRATION`）
4. `setup.sql` を開いて「すべて実行」する。最後の結果で、すべてのテーブルの件数が 0 でなければ成功
5. `part1_dbt.ipynb` から順に進める
6. 終わったら `cleanup.sql` を実行する（任意）

遅れた場合は、正解例で次の Part に追いつけます。

| 追いつく場所 | 正解例 |
|---|---|
| Part 2 の前 | `answers/dbt_mfg/` を Project に選んで Build |
| デモの前 | `answers/part2_ml_answer.ipynb` を上から実行 |

## 作成されるオブジェクト

| 種類 | 名前 |
|---|---|
| ウェアハウス | `MFG_HANDSON_WH`（XSMALL） |
| データベース | `MFG_HANDSON_DB`（スキーマ RAW・DEV・ML）、`MFG_HANDSON_GIT_DB`（Git 連携） |
| 特徴量テーブル | `MFG_HANDSON_DB.DEV.FCT_LOT_FEATURES` |
| モデル | `MFG_HANDSON_DB.ML.LOT_DEFECT_MODEL` |
| 予測結果 | `MFG_HANDSON_DB.ML.LOT_DEFECT_PREDICTIONS` |

## リポジトリの構成

```
load.sql / setup.sql / cleanup.sql
part1_dbt.ipynb                  # labs/part1_dbt.md から生成
part2_agentic_ml.ipynb           # labs/part2_agentic_ml.md から生成
labs/                            # Notebook の原稿（編集はこちらで行う）
data/*.csv                       # scripts/generate_data.py で生成した生データ
dbt_mfg/                         # 受講者が CoCo と作り始める dbt プロジェクトのひな形
answers/dbt_mfg/                 # Part 1 の正解例
answers/part2_ml_answer.md       # Part 2 の正解例（.ipynb を生成）
demo/README.md                   # App Runtime の講師デモの手順
scripts/                         # データと Notebook の生成スクリプト
tests/                           # 生成スクリプトのテストと、アカウントでの通し実行
```

## 生データに入れたもの

| 対象 | Part 1（dbt）で直すゆれ |
|---|---|
| `production_lots` | 完全一致の重複行（約 1%）、日付の書式（YYYY-MM-DD と YYYY/MM/DD）、`line_id` の小文字・末尾空白、`shift` のコード値（日勤・夜勤と D・N） |
| `process_conditions` | 金型温度の摂氏と華氏の混在、射出圧力と樹脂水分の欠損 |
| `inspection_results` | 判定のコード値（OK・ok・合格 / NG・ng・不合格） |

Part 2（Agentic ML）で学習させる、不良になる確率を上げる要因は次の 4 つです。

- 金型温度と製品の目標温度との差（L03 は 2026-10 以降に温度が高めにずれ、不良率が上がる）
- 樹脂の水分
- 前回の保全からの日数
- 夜勤

2026-12-18 以降に生産したロットは未検査で、Part 2 で不良リスクを予測する対象です。

## 講師・保守担当者向け

```bash
uv run pytest                                    # 生成スクリプトのテスト
uv run python scripts/generate_data.py           # data/*.csv を再生成
uv run python scripts/build_notebooks.py         # labs/*.md と answers/*.md から Notebook を再生成
bash tests/verify_on_account.sh <snow の接続名>  # setup.sql をアカウントで通し実行（Git の代わりに PUT を使う）
```
