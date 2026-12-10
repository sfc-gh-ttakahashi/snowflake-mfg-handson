"""リポジトリの構成のテスト（AGENTS.md の編集の規則を確かめる）。"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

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
