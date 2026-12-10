-- =============================================================
-- risk_factors.sql - 未検査ロットの不良の要因を判定するビュー（Part 3 の正解例で使う）
-- 前提: Part 1 の FCT_LOT_FEATURES と、Part 2 の LOT_DEFECT_PREDICTIONS を作成済みであること
-- 1 ロットに要因が複数ある場合は、要因ごとに 1 行になる
-- 判定のしきい値は演習用の例。実際の案件では、製品・材料ごとの管理基準に合わせる
-- =============================================================
USE ROLE ACCOUNTADMIN;
USE WAREHOUSE MFG_HANDSON_WH;

CREATE OR REPLACE VIEW MFG_HANDSON_DB.ML.LOT_RISK_FACTORS
    COMMENT = 'Part 3: 未検査ロットごとの不良の要因（金型温度のずれ・樹脂の水分・保全からの日数）'
AS
WITH base AS (
    SELECT
        p.lot_id,
        p.production_date,
        p.line_id,
        p.product_id,
        p.defect_probability,
        f.resin,
        f.material_lot,
        f.mold_temp_dev_c,
        f.resin_moisture_pct,
        f.days_since_maintenance
    FROM MFG_HANDSON_DB.ML.LOT_DEFECT_PREDICTIONS AS p
    JOIN MFG_HANDSON_DB.DEV.FCT_LOT_FEATURES AS f ON f.lot_id = p.lot_id
)

-- 金型温度が目標から 3℃ 以上ずれている
SELECT
    lot_id, production_date, line_id, product_id, resin, material_lot, defect_probability,
    'MOLD_TEMP'                                                   AS factor,
    '金型温度のずれ'                                               AS factor_label,
    '金型温度が目標から ' || TO_VARCHAR(ROUND(mold_temp_dev_c, 1)) || '℃ ずれている' AS evidence
FROM base
WHERE ABS(mold_temp_dev_c) >= 3

UNION ALL

-- 吸湿する樹脂（PBT・ABS・PC）で、水分が 0.18% 以上ある。PP・POM は吸湿しにくいので対象にしない
SELECT
    lot_id, production_date, line_id, product_id, resin, material_lot, defect_probability,
    'MOISTURE',
    '樹脂の水分',
    resin || ' の水分が ' || TO_VARCHAR(ROUND(resin_moisture_pct, 3)) || '% ある'
FROM base
WHERE resin IN ('PBT', 'ABS', 'PC')
  AND resin_moisture_pct >= 0.18

UNION ALL

-- 前回の保全から 35 日以上たっている
SELECT
    lot_id, production_date, line_id, product_id, resin, material_lot, defect_probability,
    'MAINTENANCE',
    '保全からの日数',
    '前回の保全から ' || TO_VARCHAR(days_since_maintenance) || ' 日たっている'
FROM base
WHERE days_since_maintenance >= 35;

-- 要因ごとの件数を確かめる
SELECT factor_label, COUNT(*) AS lots, ROUND(AVG(defect_probability), 3) AS avg_defect_probability
FROM MFG_HANDSON_DB.ML.LOT_RISK_FACTORS
GROUP BY factor_label
ORDER BY lots DESC;
