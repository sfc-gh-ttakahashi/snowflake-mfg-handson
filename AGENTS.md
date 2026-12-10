# AGENTS.md

dbt と Agentic ML（CoCo）の製造業ハンズオンの資材。受講者は Snowsight の Git ワークスペースでこのリポジトリを開く。

## 編集の規則

- Notebook（`part*.ipynb`、`answers/*.ipynb`）は直接編集しない。`labs/part*.md`、`answers/*.md` を編集し、`uv run python scripts/build_notebooks.py` で生成する
- `data/` は `scripts/generate_data.py` の出力。手で編集しない
- 生データのゆれ（重複・書式・単位・コード値）と、不良に効く要因は `generate_data.py` に組み込んである。変えたら次も直す
  - `tests/test_generate_data.py`
  - `answers/dbt_mfg/` の staging モデル
  - `labs/part1_dbt.md`、`labs/part2_agentic_ml.md` の説明（不良率「1 割弱」、効く要因の目安）
- `dbt_mfg/` は受講者が CoCo と作り始めるひな形。モデルは入れない。正解は `answers/dbt_mfg/` に置く
- `dbt_mfg/` と `answers/dbt_mfg/` の `dbt_project.yml`・`dbt_projects_profiles.yml`・`models/sources.yml` は同じ内容にする
- dbt の外部パッケージ（`packages.yml`）は使わない（EAI を不要にするため）

## 確認

- `uv run pytest` を通す
- SQL を変更したら `bash tests/verify_on_account.sh <接続名> ...` でアカウント上で通し実行する
