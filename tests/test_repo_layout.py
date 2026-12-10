"""リポジトリの構成のテスト（AGENTS.md の編集の規則を確かめる）。"""
from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest
import yaml

import generate_data

ROOT = Path(__file__).resolve().parent.parent
SHARED = ["dbt_project.yml", "dbt_projects_profiles.yml", "models/sources.yml"]


DBT_YAML = sorted(p.relative_to(ROOT) for d in ["dbt_mfg", "answers/dbt_mfg"] for p in (ROOT / d).rglob("*.yml"))


@pytest.mark.parametrize("path", DBT_YAML, ids=str)
def test_dbt_yaml_is_valid(path):
    # 説明文の「1: 不良」のような「コロン + 空白」は引用符で囲まないと構文エラーになる
    assert yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", SHARED)
def test_starter_and_answer_share_dbt_config(name):
    assert (ROOT / "dbt_mfg" / name).read_text(encoding="utf-8") == (ROOT / "answers" / "dbt_mfg" / name).read_text(encoding="utf-8")


def test_starter_project_has_no_models():
    assert not list((ROOT / "dbt_mfg").rglob("*.sql"))


def test_no_dbt_packages_are_used():
    assert not list(ROOT.glob("**/packages.yml"))


def test_every_source_table_is_loaded_by_setup_sql():
    setup = (ROOT / "setup.sql").read_text(encoding="utf-8")
    for csv in (ROOT / "data").glob("*.csv"):
        assert f"COPY INTO {csv.stem} " in setup


# ---- Part 1 冒頭: dbt を使わない場合 ----

BEFORE_DBT = ROOT / "before_dbt" / "build_features.sql"


def test_before_dbt_sql_keeps_duplicates_on_purpose():
    # 重複を除く処理の入れ忘れを、受講者に見つけてもらう教材なので DISTINCT を入れない
    sql = BEFORE_DBT.read_text(encoding="utf-8")
    assert "DISTINCT" not in sql.upper()


def test_before_dbt_sql_writes_to_its_own_table():
    sql = BEFORE_DBT.read_text(encoding="utf-8")
    assert "MFG_HANDSON_DB.DEV.FEATURES_WITHOUT_DBT" in sql
    assert "fct_lot_features" not in sql.lower()


# ---- Part 3: Streamlit in Snowflake ----

APP = ROOT / "answers" / "streamlit_app"


def test_setup_sql_creates_action_tables():
    setup = (ROOT / "setup.sql").read_text(encoding="utf-8")
    assert "CREATE OR REPLACE TABLE MFG_HANDSON_DB.ML.ACTION_CATALOG" in setup
    assert "CREATE OR REPLACE TABLE MFG_HANDSON_DB.ML.ACTION_REQUESTS" in setup
    assert "INSERT INTO MFG_HANDSON_DB.ML.ACTION_CATALOG" in setup


def test_action_catalog_covers_every_risk_factor():
    # 要因のビューが出す要因のすべてに、推奨の対処がある
    setup = (ROOT / "setup.sql").read_text(encoding="utf-8")
    factors = (APP / "risk_factors.sql").read_text(encoding="utf-8")
    for factor in ["MOLD_TEMP", "MOISTURE", "MAINTENANCE"]:
        assert f"'{factor}'" in factors
        assert f"'{factor}'" in setup
    assert "'COMMON'" in setup


def test_risk_factors_view_limits_moisture_to_hygroscopic_resins():
    sql = (APP / "risk_factors.sql").read_text(encoding="utf-8")
    assert "CREATE OR REPLACE VIEW MFG_HANDSON_DB.ML.LOT_RISK_FACTORS" in sql
    for resin in generate_data.HYGROSCOPIC_RESINS:
        assert f"'{resin}'" in sql


def test_streamlit_answer_is_valid_python_and_uses_action_tables():
    source = (APP / "streamlit_app.py").read_text(encoding="utf-8")
    ast.parse(source)
    for table in ["LOT_DEFECT_PREDICTIONS", "LOT_RISK_FACTORS", "ACTION_CATALOG", "ACTION_REQUESTS"]:
        assert table in source
    assert "AI_COMPLETE" in source


def test_what_if_template_is_valid_python():
    source = (APP / "templates" / "what_if.py").read_text(encoding="utf-8")
    ast.parse(source)
    assert "LOT_DEFECT_MODEL" in source


def test_streamlit_answer_uses_container_runtime_and_ships_all_artifacts():
    manifest = yaml.safe_load((APP / "snowflake.yml").read_text(encoding="utf-8"))
    (entity,) = manifest["entities"].values()
    assert entity["runtime_name"] == "SYSTEM$ST_CONTAINER_RUNTIME_PY3_11"
    assert entity["main_file"] in entity["artifacts"]
    assert "pyproject.toml" in entity["artifacts"]
    assert all((APP / a).exists() for a in entity["artifacts"])


def test_streamlit_answer_needs_no_external_access():
    # 依存が streamlit[snowflake] だけなら、PyPI 用の外部アクセス統合（EAI）が要らない
    project = tomllib.loads((APP / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["dependencies"] == ["streamlit[snowflake]"]
    manifest = yaml.safe_load((APP / "snowflake.yml").read_text(encoding="utf-8"))
    (entity,) = manifest["entities"].values()
    assert "external_access_integrations" not in entity
