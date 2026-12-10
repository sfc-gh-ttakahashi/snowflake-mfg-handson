-- =============================================================
-- setup.sql - ハンズオン共通の事前セットアップ
-- 前提: load.sql を実行済みであること
-- 生データは、Part 1（dbt）で直すゆれを残すため、すべての列を VARCHAR で読み込む
-- =============================================================

-- -----------------------------------------------
-- Step 1. クロスリージョン推論・ウェアハウス
-- -----------------------------------------------
USE ROLE ACCOUNTADMIN;

-- 東京リージョンで未提供のモデルを CoCo から使えるようにする
ALTER ACCOUNT SET CORTEX_ENABLED_CROSS_REGION = 'ANY_REGION';

CREATE WAREHOUSE IF NOT EXISTS MFG_HANDSON_WH
    WAREHOUSE_SIZE      = 'XSMALL'
    AUTO_SUSPEND        = 60
    AUTO_RESUME         = TRUE
    INITIALLY_SUSPENDED = TRUE
    COMMENT             = 'dbt・Agentic ML ハンズオン用ウェアハウス';
USE WAREHOUSE MFG_HANDSON_WH;

-- -----------------------------------------------
-- Step 2. データベース・スキーマ・ステージ
-- -----------------------------------------------
CREATE OR REPLACE DATABASE MFG_HANDSON_DB
    COMMENT = 'dbt・Agentic ML ハンズオン: 演習データ';
CREATE OR REPLACE SCHEMA MFG_HANDSON_DB.RAW
    COMMENT = '生データ（CSV をそのまま読み込んだもの。dbt の source）';
CREATE OR REPLACE SCHEMA MFG_HANDSON_DB.DEV
    COMMENT = 'dbt が作るモデルの出力先（Part 1）';
CREATE OR REPLACE SCHEMA MFG_HANDSON_DB.ML
    COMMENT = 'モデルと予測結果の出力先（Part 2）';
USE SCHEMA MFG_HANDSON_DB.RAW;

CREATE OR REPLACE STAGE data_stage
    ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE')
    DIRECTORY  = (ENABLE = TRUE)
    COMMENT    = 'CSV 用ステージ';

-- -----------------------------------------------
-- Step 3. Git リポジトリからステージへファイルをコピー
-- -----------------------------------------------
-- BEGIN GIT COPY（tests/verify_on_account.sh はこの範囲を PUT に置き換える）
COPY FILES INTO @data_stage
FROM @MFG_HANDSON_GIT_DB.GIT.mfg_handson_git_repo/branches/main/
PATTERN = 'data/.*[.]csv';
-- END GIT COPY

ALTER STAGE data_stage REFRESH;

-- -----------------------------------------------
-- Step 4. テーブル作成とデータ投入
-- -----------------------------------------------
CREATE OR REPLACE FILE FORMAT csv_format
    TYPE                         = 'CSV'
    SKIP_HEADER                  = 1
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    ENCODING                     = 'UTF8'
    COMMENT                      = 'ヘッダー付き UTF-8 CSV';

CREATE OR REPLACE TABLE lines (
    line_id        VARCHAR COMMENT 'ラインID（L01〜L04）',
    line_name      VARCHAR COMMENT 'ライン名',
    process        VARCHAR COMMENT '工程',
    installed_year VARCHAR COMMENT '設備の導入年'
) COMMENT = '生データ: 製造ラインマスタ';

CREATE OR REPLACE TABLE products (
    product_id         VARCHAR COMMENT '製品ID',
    product_name       VARCHAR COMMENT '製品名',
    resin              VARCHAR COMMENT '樹脂の種類（PP・PBT・POM・ABS・PC）',
    line_id            VARCHAR COMMENT '製造するラインID',
    target_mold_temp_c VARCHAR COMMENT '目標の金型温度（℃）'
) COMMENT = '生データ: 製品マスタ';

CREATE OR REPLACE TABLE production_lots (
    lot_id          VARCHAR COMMENT 'ロットID',
    production_date VARCHAR COMMENT '生産日（YYYY-MM-DD と YYYY/MM/DD が混在）',
    line_id         VARCHAR COMMENT 'ラインID（小文字・末尾空白が混在）',
    product_id      VARCHAR COMMENT '製品ID',
    shift           VARCHAR COMMENT 'シフト（日勤・夜勤と D・N が混在）',
    produced_qty    VARCHAR COMMENT '生産数',
    cycle_time_sec  VARCHAR COMMENT 'サイクルタイム（秒）',
    operator_id     VARCHAR COMMENT '作業者ID'
) COMMENT = '生データ: 生産ロット（重複行を含む）';

CREATE OR REPLACE TABLE process_conditions (
    lot_id                 VARCHAR COMMENT 'ロットID',
    mold_temp              VARCHAR COMMENT '金型温度（単位は temp_unit）',
    temp_unit              VARCHAR COMMENT '温度の単位（C: 摂氏、F: 華氏）',
    injection_pressure_mpa VARCHAR COMMENT '射出圧力（MPa。欠損あり）',
    holding_time_sec       VARCHAR COMMENT '保圧時間（秒）',
    resin_moisture_pct     VARCHAR COMMENT '樹脂の水分率（%。欠損あり）',
    material_lot           VARCHAR COMMENT '材料ロット'
) COMMENT = '生データ: ロットごとの成形条件';

CREATE OR REPLACE TABLE inspection_results (
    lot_id          VARCHAR COMMENT 'ロットID',
    inspected_at    VARCHAR COMMENT '検査日時',
    inspection_item VARCHAR COMMENT '検査項目（DIM: 寸法、WGT: 重量、APP: 外観）',
    measured_value  VARCHAR COMMENT '測定値',
    judgment        VARCHAR COMMENT '判定（OK・ok・合格 / NG・ng・不合格 が混在）'
) COMMENT = '生データ: 品質検査結果（ロット×検査項目）';

CREATE OR REPLACE TABLE maintenance_logs (
    maintenance_id   VARCHAR COMMENT '保全ID',
    line_id          VARCHAR COMMENT 'ラインID',
    maintenance_date VARCHAR COMMENT '保全日',
    maintenance_type VARCHAR COMMENT '保全の種類',
    description      VARCHAR COMMENT '作業内容'
) COMMENT = '生データ: 保全履歴';

COPY INTO lines              FROM @data_stage/data/lines.csv              FILE_FORMAT = csv_format;
COPY INTO products           FROM @data_stage/data/products.csv           FILE_FORMAT = csv_format;
COPY INTO production_lots    FROM @data_stage/data/production_lots.csv    FILE_FORMAT = csv_format;
COPY INTO process_conditions FROM @data_stage/data/process_conditions.csv FILE_FORMAT = csv_format;
COPY INTO inspection_results FROM @data_stage/data/inspection_results.csv FILE_FORMAT = csv_format;
COPY INTO maintenance_logs   FROM @data_stage/data/maintenance_logs.csv   FILE_FORMAT = csv_format;

-- -----------------------------------------------
-- Step 5. Part 3（Streamlit）で使う、対処のマスタと依頼のテーブル
-- -----------------------------------------------
-- 推奨の対処は、射出成形の不良対策の公開資料を参考にした例。数値の条件は材料メーカーの推奨に従う
CREATE OR REPLACE TABLE MFG_HANDSON_DB.ML.ACTION_CATALOG (
    action_id        VARCHAR COMMENT '対処ID',
    factor           VARCHAR COMMENT '対象の要因（MOLD_TEMP: 金型温度のずれ、MOISTURE: 樹脂の水分、MAINTENANCE: 保全からの日数、COMMON: 要因によらない）',
    target_level     VARCHAR COMMENT '対処の単位（LINE: ライン、MATERIAL_LOT: 材料ロット、LOT: ロット）',
    action_name      VARCHAR COMMENT '対処の名前',
    owner_team       VARCHAR COMMENT '対処を担当するチーム',
    request_template VARCHAR COMMENT '依頼文のテンプレート。{target}・{n_lots}・{avg_prob}・{evidence} に値を入れる'
) COMMENT = 'Part 3: 不良の要因ごとの推奨の対処';

INSERT INTO MFG_HANDSON_DB.ML.ACTION_CATALOG VALUES
    ('A01', 'MOLD_TEMP', 'LINE', '金型温度調節機の点検（設定・流量・冷却回路）', '保全課',
     '{target} の金型温度調節機の点検をお願いします。不良リスクの高い未検査ロットが {n_lots} 件あり（平均の不良確率 {avg_prob}）、{evidence}。'),
    ('A02', 'MOLD_TEMP', 'LINE', '成形条件（金型温度の設定）の見直し', '製造技術課',
     '{target} の成形条件の見直しをお願いします。不良リスクの高い未検査ロットが {n_lots} 件あり（平均の不良確率 {avg_prob}）、{evidence}。'),
    ('A03', 'MOISTURE', 'MATERIAL_LOT', '材料ロットの除湿乾燥のやり直し', '製造課',
     '材料ロット {target} の除湿乾燥のやり直しをお願いします。この材料ロットから作った不良リスクの高い未検査ロットが {n_lots} 件あり（平均の不良確率 {avg_prob}）、{evidence}。'),
    ('A04', 'MOISTURE', 'MATERIAL_LOT', '乾燥機の温度・露点・乾燥時間の確認', '保全課',
     '材料ロット {target} を乾燥した乾燥機の温度・露点・乾燥時間の確認をお願いします。{evidence}（対象の未検査ロット {n_lots} 件、平均の不良確率 {avg_prob}）。'),
    ('A05', 'MAINTENANCE', 'LINE', '定期保全の前倒し（金型・ベントの清掃、ヒーターの点検）', '保全課',
     '{target} の定期保全の前倒しをお願いします。{evidence}。不良リスクの高い未検査ロットが {n_lots} 件あります（平均の不良確率 {avg_prob}）。'),
    ('A06', 'COMMON', 'LOT', '全数検査', '品質保証課',
     'ロット {target} の全数検査をお願いします。不良確率は {avg_prob} で、{evidence}。'),
    ('A07', 'COMMON', 'LOT', '抜き取り検査の強化', '品質保証課',
     'ロット {target} の抜き取り検査の強化をお願いします。不良確率は {avg_prob} で、{evidence}。'),
    ('A08', 'COMMON', 'LOT', '出荷の保留', '品質保証課',
     'ロット {target} の出荷の保留をお願いします。不良確率は {avg_prob} で、{evidence}。');

CREATE OR REPLACE TABLE MFG_HANDSON_DB.ML.ACTION_REQUESTS (
    request_id   VARCHAR       DEFAULT UUID_STRING() COMMENT '依頼ID',
    action_id    VARCHAR       COMMENT '対処ID（ACTION_CATALOG）',
    target_level VARCHAR       COMMENT '対処の単位（LINE・MATERIAL_LOT・LOT）',
    target_id    VARCHAR       COMMENT '対処の対象（ラインID・材料ロット・ロットID）',
    lot_count    NUMBER        COMMENT '対処の対象になる未検査ロットの数',
    owner_team   VARCHAR       COMMENT '依頼先のチーム',
    due_date     DATE          COMMENT '期限',
    request_text VARCHAR       COMMENT '依頼文',
    status       VARCHAR       DEFAULT '未着手' COMMENT '状況（未着手・対応中・完了）',
    created_by   VARCHAR       COMMENT '依頼したユーザー',
    created_at   TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP() COMMENT '依頼した日時'
) COMMENT = 'Part 3: Streamlit アプリから品質担当が出した対処の依頼と、その状況';

-- -----------------------------------------------
-- Step 6. 確認（件数が 0 のテーブルがなければ成功）
-- -----------------------------------------------
SELECT 'lines' AS table_name, COUNT(*) AS row_count FROM lines
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'production_lots', COUNT(*) FROM production_lots
UNION ALL SELECT 'process_conditions', COUNT(*) FROM process_conditions
UNION ALL SELECT 'inspection_results', COUNT(*) FROM inspection_results
UNION ALL SELECT 'maintenance_logs', COUNT(*) FROM maintenance_logs
UNION ALL SELECT 'action_catalog', COUNT(*) FROM MFG_HANDSON_DB.ML.ACTION_CATALOG;
