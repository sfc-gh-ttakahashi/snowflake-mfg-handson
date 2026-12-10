-- 製品マスタ
SELECT
    product_id,
    product_name,
    resin,
    UPPER(TRIM(line_id))              AS line_id,
    TRY_TO_DOUBLE(target_mold_temp_c) AS target_mold_temp_c
FROM {{ source('raw', 'products') }}
