-- =============================================================
-- cleanup.sql - ハンズオンで作成したオブジェクトの削除
-- トライアルのクレジットを残したい場合に実行してください。
-- Workspaces のワークスペースは、画面から削除してください。
-- =============================================================
USE ROLE ACCOUNTADMIN;

DROP DATABASE IF EXISTS MFG_HANDSON_DB;
DROP DATABASE IF EXISTS MFG_HANDSON_GIT_DB;
DROP WAREHOUSE IF EXISTS MFG_HANDSON_WH;
DROP API INTEGRATION IF EXISTS mfg_handson_git_integration;
