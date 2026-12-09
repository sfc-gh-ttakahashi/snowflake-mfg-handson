-- 成形条件: 金型温度を摂氏にそろえ、数値に変換する（欠損は NULL のまま残す）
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
FROM {{ source('raw', 'process_conditions') }}
