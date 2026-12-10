# 講師デモ: Streamlit in Snowflake と App Runtime の使い分け（10分）

参加者はデモを見るだけです。デモは **講師の有償アカウント** で行います（App Runtime はトライアルアカウントでは使えない）。

## 伝えること

- Part 3 で作った Streamlit in Snowflake のアプリと同じ予測結果を、App Runtime のアプリでも表示できる
- どちらを使うかは難易度ではなく、**使う人の操作・開発と保守の体制・画面の自由度** で選ぶ
- どちらのアプリも CoCo に依頼して作れる

## 事前準備（デモの前日まで）

1. 講師のアカウントで `setup.sql`、Part 1 の正解（`answers/dbt_mfg` を Build）、Part 2 の正解（`answers/part2_ml_answer.ipynb`）を実行し、
   `MFG_HANDSON_DB.ML.LOT_DEFECT_PREDICTIONS` を作っておく
2. Part 3 の正解例をデプロイしておく（`cd answers/streamlit_app && snow streamlit deploy --replace -c <接続名>`）。
   `snowflake.yml` の `compute_pool` は、講師のアカウントの `DEFAULT_STREAMLIT_COMPUTE_POOL` の値に合わせる
3. 既存の App Runtime × CoCo ハンズオン教材の生産ライン監視アプリを、`LOT_DEFECT_PREDICTIONS` を読むように変えてデプロイしておく。
   初回のデプロイは最大 8〜9 分かかった実績があるため、当日はデプロイ済みの状態から始める
4. 他のロールと共有して見せる場合は、管理者が App Development Setup を済ませ、アプリを標準のデータベースに置く
   （個人データベースのアプリは共有できない）

## デモの流れ

1. Part 3 の Streamlit のアプリと、App Runtime のアプリを並べて開き、同じ予測結果を表示していることを見せる（3 分）
2. 次の表で使い分けを説明する（5 分）

   | 観点 | Streamlit in Snowflake | App Runtime |
   |---|---|---|
   | 開発する言語 | Python だけ | Next.js などの Web の技術 |
   | 向いている操作 | 絞り込み・フォームの送信など、短く目的の絞られた操作 | 複数の画面と複数のユーザーで進める業務 |
   | 画面の自由度 | 標準の部品とテーマで調整する | 自社のデザインに合わせて自由に作る |
   | 保守するもの | Python のコード 1 式 | フロントエンドのビルドと npm の依存関係 |

3. 今回の業務（不良リスクを見て要因を絞り、対処を依頼し、状況を更新する）は、短い操作の組み合わせで、Python のコード 1 式で保守できるので、Streamlit in Snowflake が向いている理由を説明する。依頼が複数の部署にまたがる承認の流れ（起票 → 承認 → 作業 → 確認）まで広げる場合は、App Runtime が候補になることも伝える（2 分）

## 予備

App Runtime のアプリが起動しない場合は、事前に撮った画面のスクリーンショットで説明する。
