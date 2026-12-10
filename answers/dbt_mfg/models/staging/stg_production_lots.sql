-- 生産ロット: 重複行を除き、日付・ライン・シフトの表記をそろえる
WITH src AS (
    SELECT DISTINCT * FROM {{ source('raw', 'production_lots') }}
)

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
    TRY_TO_DOUBLE(cycle_time_sec)                   AS cycle_time_sec,
    operator_id
FROM src
