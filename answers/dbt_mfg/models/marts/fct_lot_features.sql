-- ロット単位の特徴量テーブル（Part 2 の Agentic ML の入力）
-- is_defective: 検査項目のどれかが NG なら 1。未検査のロットは NULL（不良リスクを予測する対象）
WITH lots AS (
    SELECT * FROM {{ ref('stg_production_lots') }}
),

conditions AS (
    SELECT * FROM {{ ref('stg_process_conditions') }}
),

products AS (
    SELECT * FROM {{ ref('stg_products') }}
),

inspections AS (
    SELECT
        lot_id,
        MAX(IFF(judgment = 'NG', 1, 0)) AS is_defective
    FROM {{ ref('stg_inspection_results') }}
    GROUP BY lot_id
),

-- 生産日以前で直近の保全日
last_maintenance AS (
    SELECT
        l.lot_id,
        m.maintenance_date AS last_maintenance_date
    FROM lots AS l
    JOIN {{ ref('stg_maintenance_logs') }} AS m
        ON m.line_id = l.line_id
       AND m.maintenance_date <= l.production_date
    QUALIFY ROW_NUMBER() OVER (PARTITION BY l.lot_id ORDER BY m.maintenance_date DESC) = 1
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
    c.mold_temp_c - p.target_mold_temp_c                    AS mold_temp_dev_c,
    c.injection_pressure_mpa,
    c.holding_time_sec,
    c.resin_moisture_pct,
    c.material_lot,
    DATEDIFF('day', lm.last_maintenance_date, l.production_date) AS days_since_maintenance,
    i.lot_id IS NOT NULL                                    AS is_inspected,
    i.is_defective
FROM lots AS l
JOIN conditions AS c ON c.lot_id = l.lot_id
JOIN products AS p ON p.product_id = l.product_id
LEFT JOIN last_maintenance AS lm ON lm.lot_id = l.lot_id
LEFT JOIN inspections AS i ON i.lot_id = l.lot_id
