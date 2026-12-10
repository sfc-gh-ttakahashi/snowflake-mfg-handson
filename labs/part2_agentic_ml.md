# Part 2 : CoCo で不良ロットを予測するモデルを作る（Agentic ML・55分）

## シナリオ

Part 1 で作った `MFG_HANDSON_DB.DEV.fct_lot_features` には、検査済みのロットの不良フラグ（`is_defective`）があります。
12 月 18 日以降に生産したロットはまだ検査していません。

この Part では、CoCo に **「どのロットが不良になりそうか」を予測するモデル** を作らせ、
未検査のロットの不良リスクを予測します。
人が担当するのは、CoCo が出す計画の確認と、結果の判断です。

```sql
-- コンテキスト設定
USE ROLE ACCOUNTADMIN;
USE WAREHOUSE MFG_HANDSON_WH;
USE SCHEMA MFG_HANDSON_DB.ML;
```

```sql
-- 学習に使えるロット（検査済み）と、予測の対象（未検査）の件数
SELECT is_inspected, COUNT(*) AS lots, SUM(is_defective) AS defective_lots
FROM MFG_HANDSON_DB.DEV.fct_lot_features
GROUP BY is_inspected;
```

---
## 1. Notebook を作り、CoCo に依頼する

1. Workspaces で **+ » Notebook** を選び、`lot_defect_model.ipynb` を作る
2. Notebook をコンピュートに接続する（構成はデフォルトのままでよい）
3. 画面右側の **CoCo** のパネルを開き、次の依頼文を送る

```text
MFG_HANDSON_DB.DEV.FCT_LOT_FEATURES から、ロットが不良になるか（IS_DEFECTIVE）を予測する
分類モデルを、この Notebook で作ってください。

- 学習には IS_INSPECTED = TRUE のロットだけを使う
- PRODUCTION_DATE で時間順に分け、2026-11-15 以降の検査済みロットを評価用にする
- 不良は全体の 1 割弱しかないので、評価指標は ROC AUC と PR AUC にする
- LOT_ID、PRODUCTION_DATE、IS_INSPECTED、IS_DEFECTIVE は特徴量に使わない
- 進める前に、計画（タスクの種類・評価指標・特徴量・検証方法・試すモデル）を見せて、確認を取る
```

---
## 2. CoCo の計画を確認して承認する

CoCo の計画を読み、次の点を確認してから承認します。

- 未検査のロット（`IS_DEFECTIVE` が NULL）を学習に入れていないか
- 評価用のデータが、学習用より後の期間になっているか（未来のデータで学習していないか）
- 欠損値（射出圧力・樹脂水分）の扱いが書かれているか

計画に問題があれば、承認せずに CoCo に修正を指示します。

---
## 3. 学習と評価の結果を読み、改善を指示する

CoCo が学習と評価を終えたら、結果を読みます。続けて、次のような改善を指示してみてください。

```text
評価結果を見て、改善できる点を 2 つ提案して、1 つ試してください。
特徴量の重要度も表示して、どの要因が不良に効いているかを製造現場の言葉で説明してください。
```

> 説明の目安: 金型温度の目標からのずれ（`MOLD_TEMP_DEV_C`）、樹脂の水分（`RESIN_MOISTURE_PCT`）、
> 前回の保全からの日数（`DAYS_SINCE_MAINTENANCE`）が効いていれば、データに仕込んだ関係を学習できています。
> 樹脂の水分が不良に効くのは、吸湿する樹脂（PBT・ABS・PC）のロットだけです。PP・POM は吸湿しにくく、通常は乾燥が要りません。
> CoCo の説明が、樹脂の種類による違いに触れているかも確かめてください。

---
## 4. モデルを登録し、未検査のロットを予測する

```text
いちばん良いモデルを Model Registry に MFG_HANDSON_DB.ML.LOT_DEFECT_MODEL（バージョン V1）として登録してください。
Part 3 のアプリから SQL で呼べるよう、target_platforms に WAREHOUSE を指定してください。
そのモデルで IS_INSPECTED = FALSE のロットの不良確率を予測し、
MFG_HANDSON_DB.ML.LOT_DEFECT_PREDICTIONS に LOT_ID, PRODUCTION_DATE, LINE_ID, PRODUCT_ID, DEFECT_PROBABILITY の列で保存してください。
```

> **CoCo で作成できなかった場合:** `answers/part2_ml_answer.ipynb` を開いて上から実行すると、
> 正解例のモデルの登録と、予測結果の保存まで行えます。

---
## 5. 結果を確認する

```sql
-- 登録したモデル
SHOW MODELS IN SCHEMA MFG_HANDSON_DB.ML;
```

```sql
-- 不良リスクの高い未検査ロット 上位 10 件
SELECT lot_id, production_date, line_id, product_id, ROUND(defect_probability, 3) AS defect_probability
FROM MFG_HANDSON_DB.ML.lot_defect_predictions
ORDER BY defect_probability DESC
LIMIT 10;
```

```sql
-- ライン別の平均不良リスク
SELECT line_id, COUNT(*) AS lots, ROUND(AVG(defect_probability), 3) AS avg_defect_probability
FROM MFG_HANDSON_DB.ML.lot_defect_predictions
GROUP BY line_id
ORDER BY avg_defect_probability DESC;
```

次の Part 3 では、この予測結果を、現場の品質担当が使う Streamlit in Snowflake のアプリにします。
