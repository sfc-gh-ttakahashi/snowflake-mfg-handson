-- =============================================================
-- load.sql - Git 連携の作成
-- 新規 SQL ファイルに貼り付けて「すべて実行」してください。
-- 実行後、Workspaces の「From Git repository」で
-- https://github.com/sfc-gh-ttakahashi/snowflake-mfg-handson を開きます。
-- =============================================================
USE ROLE ACCOUNTADMIN;

CREATE DATABASE IF NOT EXISTS MFG_HANDSON_GIT_DB
    COMMENT = 'dbt・Agentic ML ハンズオン: Git 連携用';
CREATE SCHEMA IF NOT EXISTS MFG_HANDSON_GIT_DB.GIT
    COMMENT = 'dbt・Agentic ML ハンズオン: Git リポジトリ';
USE SCHEMA MFG_HANDSON_GIT_DB.GIT;

-- 公開リポジトリなので認証情報（SECRET）は不要
CREATE OR REPLACE API INTEGRATION mfg_handson_git_integration
    API_PROVIDER         = git_https_api
    API_ALLOWED_PREFIXES = ('https://github.com/sfc-gh-ttakahashi/')
    ENABLED              = TRUE
    COMMENT              = 'dbt・Agentic ML ハンズオン: GitHub 連携';

CREATE OR REPLACE GIT REPOSITORY mfg_handson_git_repo
    API_INTEGRATION = mfg_handson_git_integration
    ORIGIN          = 'https://github.com/sfc-gh-ttakahashi/snowflake-mfg-handson.git'
    COMMENT         = 'dbt・Agentic ML ハンズオン資材';

ALTER GIT REPOSITORY mfg_handson_git_repo FETCH;

-- ファイルが見えれば成功
LS @mfg_handson_git_repo/branches/main/;
