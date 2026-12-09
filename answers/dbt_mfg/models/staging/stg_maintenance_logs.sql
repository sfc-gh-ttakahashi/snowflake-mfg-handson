-- 保全履歴
SELECT
    maintenance_id,
    UPPER(TRIM(line_id))           AS line_id,
    TRY_TO_DATE(maintenance_date)  AS maintenance_date,
    maintenance_type,
    description
FROM {{ source('raw', 'maintenance_logs') }}
