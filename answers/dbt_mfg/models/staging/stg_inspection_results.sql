-- 品質検査結果: 判定のコード値を OK / NG にそろえる
SELECT
    lot_id,
    TRY_TO_TIMESTAMP_NTZ(inspected_at) AS inspected_at,
    inspection_item,
    TRY_TO_DOUBLE(measured_value)      AS measured_value,
    CASE
        WHEN UPPER(judgment) = 'OK' OR judgment = '合格'   THEN 'OK'
        WHEN UPPER(judgment) = 'NG' OR judgment = '不合格' THEN 'NG'
    END                                AS judgment
FROM {{ source('raw', 'inspection_results') }}
