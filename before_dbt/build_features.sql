-- =============================================================
-- build_features.sql - dbt を使わずに特徴量テーブルを作る（Part 1 冒頭の比較用）
-- 前任者が 1 本の SQL で書いたという想定。変換の内容は answers/dbt_mfg と同じだが、
-- 生産ロットの重複行を除く処理だけが入っていない（よくある入れ忘れ）。
-- このファイルは教材なので、直さずにそのまま実行する。
-- =============================================================
USE ROLE ACCOUNTADMIN;
USE WAREHOUSE MFG_HANDSON_WH;

CREATE OR REPLACE TABLE MFG_HANDSON_DB.DEV.FEATURES_WITHOUT_DBT
    COMMENT = 'dbt を使わずに 1 本の SQL で作った特徴量テーブル（Part 1 の比較用。重複を含む）'
AS
WITH lots AS (
    SELECT
        lot_id,
        TRY_TO_DATE(REPLACE(production_date, '/', '-')) AS production_date,
        UPPER(TRIM(line_id))                            AS line_id,
        product_id,
        CASE
            WHEN shift IN ('日勤', 'D') THEN '日勤'
            WHEN shift IN ('夜勤', 'N') THEN '夜勤'
        END                                             AS shift,
        TRY_TO_NUMBER(produced_qty)                     AS produced_qty,
        TRY_TO_DOUBLE(cycle_time_sec)                   AS cycle_time_sec
    FROM MFG_HANDSON_DB.RAW.production_lots
),

conditions AS (
    SELECT
        lot_id,
        CASE
            WHEN temp_unit = 'F' THEN ROUND((TRY_TO_DOUBLE(mold_temp) - 32) * 5 / 9, 1)
            ELSE TRY_TO_DOUBLE(mold_temp)
        END                                    AS mold_temp_c,
        TRY_TO_DOUBLE(injection_pressure_mpa) AS injection_pressure_mpa,
        TRY_TO_DOUBLE(holding_time_sec)       AS holding_time_sec,
        TRY_TO_DOUBLE(resin_moisture_pct)     AS resin_moisture_pct,
        material_lot
    FROM MFG_HANDSON_DB.RAW.process_conditions
),

products AS (
    SELECT product_id, resin, TRY_TO_DOUBLE(target_mold_temp_c) AS target_mold_temp_c
    FROM MFG_HANDSON_DB.RAW.products
),

inspections AS (
    SELECT
        lot_id,
        MAX(IFF(UPPER(judgment) = 'NG' OR judgment = '不合格', 1, 0)) AS is_defective
    FROM MFG_HANDSON_DB.RAW.inspection_results
    GROUP BY lot_id
),

last_maintenance AS (
    SELECT
        l.lot_id,
        l.production_date,
        TRY_TO_DATE(m.maintenance_date) AS last_maintenance_date
    FROM lots AS l
    JOIN MFG_HANDSON_DB.RAW.maintenance_logs AS m
        ON UPPER(TRIM(m.line_id)) = l.line_id
       AND TRY_TO_DATE(m.maintenance_date) <= l.production_date
    QUALIFY ROW_NUMBER() OVER (PARTITION BY l.lot_id, l.production_date ORDER BY m.maintenance_date DESC) = 1
)

SELECT
    l.lot_id,
    l.production_date,
    l.line_id,
    l.product_id,
    p.resin,
    l.shift,
    l.produced_qty,
    l.cycle_time_sec,
    c.mold_temp_c,
    p.target_mold_temp_c,
    c.mold_temp_c - p.target_mold_temp_c                         AS mold_temp_dev_c,
    c.injection_pressure_mpa,
    c.holding_time_sec,
    c.resin_moisture_pct,
    c.material_lot,
    DATEDIFF('day', lm.last_maintenance_date, l.production_date) AS days_since_maintenance,
    i.lot_id IS NOT NULL                                         AS is_inspected,
    i.is_defective
FROM lots AS l
JOIN conditions AS c ON c.lot_id = l.lot_id
JOIN products AS p ON p.product_id = l.product_id
LEFT JOIN last_maintenance AS lm ON lm.lot_id = l.lot_id AND lm.production_date = l.production_date
LEFT JOIN inspections AS i ON i.lot_id = l.lot_id;

-- 完了したら件数を確かめる
SELECT COUNT(*) AS row_count FROM MFG_HANDSON_DB.DEV.FEATURES_WITHOUT_DBT;
