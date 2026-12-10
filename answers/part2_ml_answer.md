# Part 2 正解例: 不良ロットを予測するモデル

CoCo でモデルを作れなかった場合に、上から順に実行してください。
Part 1 の `MFG_HANDSON_DB.DEV.FCT_LOT_FEATURES` を作ってあることが前提です。

```python
# データの読み込み
from snowflake.snowpark.context import get_active_session

session = get_active_session()
df = session.table("MFG_HANDSON_DB.DEV.FCT_LOT_FEATURES").to_pandas()
print(df.shape)
df.head()
```

```python
# 特徴量の作成（ライン・樹脂・シフトは 0/1 の列に変換する。欠損は XGBoost がそのまま扱う）
import pandas as pd

NUMERIC = [
    "PRODUCED_QTY", "CYCLE_TIME_SEC", "MOLD_TEMP_DEV_C", "INJECTION_PRESSURE_MPA",
    "HOLDING_TIME_SEC", "RESIN_MOISTURE_PCT", "DAYS_SINCE_MAINTENANCE",
]


def make_features(frame: pd.DataFrame) -> pd.DataFrame:
    x = frame[NUMERIC].astype(float).copy()
    x["ABS_MOLD_TEMP_DEV_C"] = x["MOLD_TEMP_DEV_C"].abs()
    x["IS_NIGHT_SHIFT"] = (frame["SHIFT"] == "夜勤").astype(int)
    for col in ["LINE_ID", "RESIN"]:
        x = x.join(pd.get_dummies(frame[col], prefix=col, dtype=int))
    return x


df["PRODUCTION_DATE"] = pd.to_datetime(df["PRODUCTION_DATE"])
features = make_features(df)
labeled = df["IS_INSPECTED"]
train = labeled & (df["PRODUCTION_DATE"] < "2026-11-15")
test = labeled & (df["PRODUCTION_DATE"] >= "2026-11-15")
y = df["IS_DEFECTIVE"]
print("学習:", train.sum(), "評価:", test.sum(), "予測対象:", (~labeled).sum())
```

```python
# 学習と評価（時間順に分けた評価用データで ROC AUC と PR AUC を見る）
from sklearn.metrics import average_precision_score, roc_auc_score
from xgboost import XGBClassifier

model = XGBClassifier(
    n_estimators=300, max_depth=3, learning_rate=0.05, subsample=0.8,
    scale_pos_weight=(y[train] == 0).sum() / (y[train] == 1).sum(), eval_metric="aucpr",
)
model.fit(features[train], y[train].astype(int))
proba = model.predict_proba(features[test])[:, 1]
print("ROC AUC:", round(roc_auc_score(y[test].astype(int), proba), 3))
print("PR AUC :", round(average_precision_score(y[test].astype(int), proba), 3))
```

```python
# 特徴量の重要度（上位 10）
importance = pd.Series(model.feature_importances_, index=features.columns).sort_values(ascending=False)
importance.head(10)
```

```python
# Model Registry に登録する
from snowflake.ml.registry import Registry

registry = Registry(session=session, database_name="MFG_HANDSON_DB", schema_name="ML")
model_version = registry.log_model(
    model,
    model_name="LOT_DEFECT_MODEL",
    version_name="V1",
    sample_input_data=features[train].head(20),
    # Notebook のコンテナランタイムでは、既定の登録先が Snowpark Container Services だけになる。
    # Part 3 のアプリから SQL（ウェアハウス）でモデルを呼べるよう、WAREHOUSE を指定する
    target_platforms=["WAREHOUSE"],
    metrics={"roc_auc": float(roc_auc_score(y[test].astype(int), proba))},
    comment="射出成形ロットの不良予測（XGBoost）",
)
model_version
```

```python
# 未検査のロットの不良確率を予測し、テーブルに保存する
scoring = df.loc[~labeled, ["LOT_ID", "PRODUCTION_DATE", "LINE_ID", "PRODUCT_ID"]].copy()
scoring["DEFECT_PROBABILITY"] = model.predict_proba(features[~labeled])[:, 1]
scoring["PRODUCTION_DATE"] = scoring["PRODUCTION_DATE"].dt.date
session.write_pandas(
    scoring.reset_index(drop=True),
    table_name="LOT_DEFECT_PREDICTIONS",
    database="MFG_HANDSON_DB",
    schema="ML",
    auto_create_table=True,
    overwrite=True,
)
scoring.sort_values("DEFECT_PROBABILITY", ascending=False).head(10)
```
