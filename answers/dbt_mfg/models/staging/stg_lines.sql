-- 製造ラインマスタ
SELECT
    UPPER(TRIM(line_id))          AS line_id,
    line_name,
    process,
    TRY_TO_NUMBER(installed_year) AS installed_year
FROM {{ source('raw', 'lines') }}
