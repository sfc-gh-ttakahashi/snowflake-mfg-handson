# AGENTS.md

dbt と Agentic ML（CoCo）の製造業ハンズオンの資材。受講者は Snowsight の Git ワークスペースでこのリポジトリを開く。

## 編集の規則

- Notebook（`part*.ipynb`、`answers/*.ipynb`）は直接編集しない。`labs/part*.md`、`answers/*.md` を編集し、`uv run python scripts/build_notebooks.py` で生成する
- `data/` は `scripts/generate_data.py` の出力。手で編集しない
- 生データのゆれ（重複・書式・単位・コード値）と、不良に効く要因は `generate_data.py` に組み込んである。変えたら次も直す
  - `tests/test_generate_data.py`
  - `answers/dbt_mfg/` の staging モデル
  - `labs/part1_dbt.md`、`labs/part2_agentic_ml.md` の説明（不良率「1 割弱」、効く要因の目安、重複ロットの件数）
  - `answers/streamlit_app/risk_factors.sql` の判定の基準と、`labs/part3_streamlit.md` の説明
- 樹脂の水分が不良に効くのは、吸湿する樹脂（`HYGROSCOPIC_RESINS`: PBT・ABS・PC）だけにする。PP・POM は吸湿しにくく、乾燥が要らないという現場の知識と合わせるため
- `FORCED_WET_MATERIAL_LOTS` は、Part 3 で「材料ロット単位の対処」を必ず見せるために、予測の対象の 12 月に乾燥不足の材料ロットを固定している。外さない
- `dbt_mfg/` は受講者が CoCo と作り始めるひな形。モデルは入れない。正解は `answers/dbt_mfg/` に置く
- `dbt_mfg/` と `answers/dbt_mfg/` の `dbt_project.yml`・`dbt_projects_profiles.yml`・`models/sources.yml` は同じ内容にする
- dbt の外部パッケージ（`packages.yml`）は使わない（EAI を不要にするため）
- `before_dbt/build_features.sql` は、重複を除く処理を入れ忘れた SQL として受講者に見せる教材。`DISTINCT` を足して直さない（Part 1 の手順書の「40 件」と合わなくなる。データを生成し直したら件数も直す）
- `answers/streamlit_app/pyproject.toml` の依存は `streamlit[snowflake]` だけにする。ほかのパッケージを足すと PyPI 用の EAI が要る
- `answers/streamlit_app/snowflake.yml` の `compute_pool` は、デプロイするアカウントの `DEFAULT_STREAMLIT_COMPUTE_POOL` の値に合わせる
- `setup.sql` の `ACTION_CATALOG` には、`risk_factors.sql` が出す要因（MOLD_TEMP・MOISTURE・MAINTENANCE）と COMMON の対処を必ず入れる
- `answers/streamlit_app/templates/what_if.py` の入力の列は、`answers/part2_ml_answer.md` の `make_features()` と同じ名前にする。正解例の `log_model` は `target_platforms=["WAREHOUSE"]` を外さない（SQL から呼べなくなる）
- アプリからの SQL は、入力値を文字列に埋め込まず `params=` で渡す

## 確認

- `uv run pytest` を通す
- SQL を変更したら `bash tests/verify_on_account.sh <接続名> ...` でアカウント上で通し実行する
