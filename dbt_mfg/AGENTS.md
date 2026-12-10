# dbt_mfg のモデル作成の規約

CoCo にモデルの作成を頼むときは「dbt_mfg/AGENTS.md の規約に従って」と書き添えてください。

- staging モデルは `models/staging/stg_<元のテーブル名>.sql`、mart は `models/marts/` に置く
- source は `{{ source('raw', '<テーブル名>') }}`、モデル同士は `{{ ref('<モデル名>') }}` で参照する
- 生データはすべて VARCHAR。型の変換には `TRY_TO_DATE`・`TRY_TO_NUMBER`・`TRY_TO_DOUBLE` を使う
- 列名は snake_case。単位がある列は名前に単位を付ける（例: `mold_temp_c`、`injection_pressure_mpa`）
- コード値は次にそろえる
  - `line_id`: 大文字・前後の空白なし（L01〜L04）
  - `shift`: `日勤` / `夜勤`
  - `judgment`: `OK` / `NG`
- 金型温度は摂氏にそろえる（華氏 F は `(値 - 32) * 5 / 9`）
- 欠損値は埋めずに NULL のまま残す（Part 2 で扱いを決める）
- テストは各モデルと同じフォルダの `schema.yml` に書く
