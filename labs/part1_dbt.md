# Part 1 : CoCo と dbt で生データを整える（70分）

## シナリオ

あなたは射出成形工場の **品質保証チームのデータ担当** です。
成形条件・検査結果・保全履歴の生データはそろっていますが、そのままでは分析にも予測にも使えません。

- 同じロットが 2 回登録されている
- 日付の書式、ラインID の大文字・小文字、シフトの書き方が揃っていない
- 金型温度に摂氏と華氏が混ざっている
- 検査の判定が `OK`・`ok`・`合格` のように何通りも書かれている

この Part では、CoCo に依頼して dbt のモデルとテストを作り、Part 2 で使う **ロット単位の特徴量テーブル** を作ります。
作業は Workspaces の dbt プロジェクト `dbt_mfg/` で行います。

| 生データ（MFG_HANDSON_DB.RAW） | 内容 |
|---|---|
| `lines` / `products` | ライン・製品のマスタ |
| `production_lots` | 生産ロット |
| `process_conditions` | ロットごとの成形条件（金型温度・射出圧力・保圧時間・樹脂水分・材料ロット） |
| `inspection_results` | 品質検査結果（ロット×検査項目） |
| `maintenance_logs` | ライン別の保全履歴 |

```sql
-- コンテキスト設定
USE ROLE ACCOUNTADMIN;
USE WAREHOUSE MFG_HANDSON_WH;
USE SCHEMA MFG_HANDSON_DB.RAW;
```

---
## 0. dbt を使わない場合（10分）

dbt を使う前に、SQL ファイルだけで特徴量テーブルを作るとどうなるかを確かめます。

| 観点 | SQL ファイルだけ | dbt |
|---|---|---|
| 処理の分け方 | 1 本の SQL にすべての処理が入る | staging・mart のモデルに分ける |
| 誤りの見つけ方 | 自分で確認の SQL を書いて実行する | テストを付けると、実行のたびに確かめられる |
| 影響範囲の見方 | SQL を読んで追う | DAG とリネージで見る |

1. Workspaces で `before_dbt/build_features.sql` を開き、「すべて実行」する
   - 前任者が 1 本の SQL で書いた、という想定のファイルです。`MFG_HANDSON_DB.DEV.FEATURES_WITHOUT_DBT` を作ります
2. エラーなく完了し、件数が表示されることを確かめる
3. 次の SQL で、同じロットが 2 行以上あるかを確かめる

```sql
-- 同じ lot_id が 2 行以上あるロットの数
SELECT COUNT(*) AS duplicated_lots
FROM (
    SELECT lot_id
    FROM MFG_HANDSON_DB.DEV.FEATURES_WITHOUT_DBT
    GROUP BY lot_id
    HAVING COUNT(*) > 1
);
```

> 結果は 40 件です。この SQL には重複行を除く処理が入っていません。
> SQL はエラーにならないので、確認の SQL を自分で書いて実行しなければ、誤りに気づきません。
> このあと dbt では、同じ誤りをテストで見つけます（手順 4）。

---
## 1. 生データのゆれを確認する

```sql
-- 同じ lot_id が複数ある行
SELECT lot_id, COUNT(*) AS n
FROM production_lots
GROUP BY lot_id
HAVING COUNT(*) > 1
ORDER BY lot_id
LIMIT 10;
```

```sql
-- ラインID・シフト・判定の書き方の種類
SELECT 'line_id' AS col, line_id AS value, COUNT(*) AS n FROM production_lots GROUP BY line_id
UNION ALL
SELECT 'shift', shift, COUNT(*) FROM production_lots GROUP BY shift
UNION ALL
SELECT 'judgment', judgment, COUNT(*) FROM inspection_results GROUP BY judgment
ORDER BY col, value;
```

```sql
-- 金型温度の単位と値の範囲
SELECT temp_unit, COUNT(*) AS n, MIN(TRY_TO_DOUBLE(mold_temp)) AS min_temp, MAX(TRY_TO_DOUBLE(mold_temp)) AS max_temp
FROM process_conditions
GROUP BY temp_unit;
```

---
## 2. dbt プロジェクトを開く

1. Workspaces のファイル一覧で `dbt_mfg/` を開く
2. 次のファイルを確認する
   - `dbt_project.yml`: プロジェクトの設定。staging はビュー、marts はテーブルとして作る
   - `dbt_projects_profiles.yml`: 出力先（`MFG_HANDSON_DB.DEV`）、ロール、ウェアハウス
   - `models/sources.yml`: 生データ（source）の定義
   - `AGENTS.md`: モデル作成の規約。CoCo への依頼文で参照させる
3. エディタ上部で Project に `dbt_mfg`、Profile に `dev` を選び、コマンドに **Compile** を選んで実行する

> 外部パッケージ（`packages.yml`）は使いません。`dbt deps` も外部アクセス統合（EAI）も不要です。

---
## 3. CoCo に staging モデルを作らせる

画面右側の **CoCo** のパネルを開き、次の依頼文を送ります。

```text
dbt_mfg プロジェクトに、models/sources.yml の 6 つの source から staging モデルを作ってください。
dbt_mfg/AGENTS.md の規約に従ってください。

- production_lots は完全一致の重複行を除く
- 日付・ラインID・シフト・判定の表記をそろえ、金型温度は摂氏にそろえる
- 作る前に、各モデルで直す内容を一覧で見せて、確認を取ってから作る
```

CoCo が提示した内容を読み、AGENTS.md の規約どおりかを確認してから承認します。
作成後、コマンドに **Run** を選んで実行し、`MFG_HANDSON_DB.DEV` にビューができたことを確認します。

---
## 4. CoCo にテストを追加させ、失敗したテストを直す

```text
staging モデルに dbt のテストを追加して、dbt test を実行してください。

- lot_id など主キーに unique と not_null
- line_id は stg_lines への relationships
- shift は 日勤・夜勤、judgment は OK・NG の accepted_values
- 失敗したテストがあれば、原因を説明してから直す
```

> テストが失敗するのは正常な流れです。失敗の原因が「モデルの直し漏れ」なのか「テストの条件の誤り」なのかを、
> CoCo の説明を読んで判断してください。
>
> 手順 0 の SQL と同じように重複行を除かずに `stg_production_lots` を作った場合は、`lot_id` の `unique` のテストが失敗し、
> 同じ誤りがテストの結果として表示されます。確認の SQL を自分で書かなくても、`dbt test` を実行するたびに確かめられます。

---
## 5. CoCo に特徴量テーブル（mart）を作らせる

```text
models/marts/fct_lot_features.sql を作ってください。ロット 1 件を 1 行にします。

- 列: lot_id, production_date, line_id, product_id, resin, shift, produced_qty, cycle_time_sec,
  mold_temp_c, target_mold_temp_c, mold_temp_dev_c（金型温度 - 製品の目標温度）,
  injection_pressure_mpa, holding_time_sec, resin_moisture_pct, material_lot,
  days_since_maintenance（生産日以前で直近の保全日からの日数）, is_inspected, is_defective
- is_defective は検査項目のどれかが NG なら 1、それ以外は 0、未検査のロットは NULL
- 直近の保全日は QUALIFY ROW_NUMBER() で 1 件に絞る
- lot_id の unique と、is_defective の accepted_values（0, 1）のテストも付ける
```

作成後、コマンドに **Build** を選んで実行します（Run と Test をまとめて行います）。

> **CoCo で作成できなかった場合:** `answers/dbt_mfg/` に正解例のプロジェクトがあります。
> Project に `answers/dbt_mfg` を選んで **Build** を実行すると、同じ `MFG_HANDSON_DB.DEV` に正解例のモデルができます。

---
## 6. DAG とリネージを確認する

1. エディタ下部の **DAG** タブを開く
2. source から `fct_lot_features` までのつながりを確認する
3. `fct_lot_features` のタイルを選び、`mold_temp_dev_c` の列レベルのリネージを確認する（どの source の列から計算されたか）

---
## 7. 結果を確認する

```sql
-- 特徴量テーブルの件数（重複を除いたロット数と一致する）
SELECT
    COUNT(*)                                  AS lots,
    COUNT_IF(is_inspected)                    AS inspected_lots,
    COUNT_IF(is_defective = 1)                AS defective_lots,
    ROUND(AVG(is_defective) * 100, 1)         AS defect_rate_pct
FROM MFG_HANDSON_DB.DEV.fct_lot_features;
```

```sql
-- ライン・月別の不良率（L03 は 10 月以降に上がっている）
SELECT
    line_id,
    DATE_TRUNC('MONTH', production_date)      AS production_month,
    ROUND(AVG(is_defective) * 100, 1)         AS defect_rate_pct
FROM MFG_HANDSON_DB.DEV.fct_lot_features
WHERE is_inspected
GROUP BY line_id, production_month
ORDER BY line_id, production_month;
```

次の Part では、このテーブルから不良になるロットを予測するモデルを、CoCo に作らせます。
