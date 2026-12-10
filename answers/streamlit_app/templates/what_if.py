"""テンプレート: 「条件を変えたら不良確率がどうなるか」を、Model Registry のモデルで計算するページの例。

Part 3 の発展課題で、受講者はこのファイルを CoCo に渡し、アプリにページを足させる。

前提
- Part 2 の正解例（answers/part2_ml_answer.ipynb）で、MFG_HANDSON_DB.ML.LOT_DEFECT_MODEL の V1 を
  target_platforms=["WAREHOUSE"] で登録してあること（ウェアハウスで SQL から呼ぶため）
- モデルの入力の列は、正解例の make_features() と同じ名前にする。受講者が CoCo で作ったモデルを使う場合は、
  SHOW FUNCTIONS IN MODEL ... で入力の列を確かめ、FEATURE_SQL を合わせる
- PREDICT_PROBA の戻り値は、クラスごとの確率を持つ OBJECT。キーの名前はモデルの登録のしかたで変わるので、
  初めに 1 回 SQL で確かめる（例: SELECT MODEL(...)!PREDICT_PROBA(...) を 1 行だけ実行する）
"""
import json

import streamlit as st

MODEL = "MODEL(MFG_HANDSON_DB.ML.LOT_DEFECT_MODEL, V1)"
LINES = ["L01", "L02", "L03", "L04"]
RESINS = ["ABS", "PBT", "PC", "POM", "PP"]

# 正解例の make_features() と同じ特徴量を、1 ロット分の値（? で渡す）から作る
_onehot = ", ".join(
    [f"IFF(line_id = '{x}', 1, 0) AS line_id_{x}" for x in LINES]
    + [f"IFF(resin = '{x}', 1, 0) AS resin_{x}" for x in RESINS]
)
FEATURE_SQL = f"""
SELECT
    produced_qty, cycle_time_sec,
    ? AS mold_temp_dev_c, injection_pressure_mpa, holding_time_sec,
    ? AS resin_moisture_pct, ? AS days_since_maintenance,
    ABS(?) AS abs_mold_temp_dev_c,
    IFF(shift = '夜勤', 1, 0) AS is_night_shift,
    {_onehot}
FROM MFG_HANDSON_DB.DEV.FCT_LOT_FEATURES
WHERE lot_id = ?
"""
_columns = (
    ["PRODUCED_QTY", "CYCLE_TIME_SEC", "MOLD_TEMP_DEV_C", "INJECTION_PRESSURE_MPA", "HOLDING_TIME_SEC",
     "RESIN_MOISTURE_PCT", "DAYS_SINCE_MAINTENANCE", "ABS_MOLD_TEMP_DEV_C", "IS_NIGHT_SHIFT"]
    + [f"LINE_ID_{x}" for x in LINES]
    + [f"RESIN_{x}" for x in RESINS]
)
# 引数はすべて列名で渡す（位置で渡すと、列の順序がずれたときに気づけない）
_named_args = ", ".join(f"{c} => {c}" for c in _columns)
PREDICT_SQL = f"SELECT {MODEL}!PREDICT_PROBA({_named_args}) AS proba FROM ({FEATURE_SQL})"


def _defect_probability(raw: str) -> float:
    """PREDICT_PROBA の戻り値（OBJECT）から、不良（クラス 1）の確率を取り出す。"""
    proba = json.loads(raw)
    return float(next(v for k, v in proba.items() if str(k).endswith("1")))


def what_if_section(session, lot: dict) -> None:
    """選んだロットについて、条件を変えたときの不良確率を表示する。lot は FCT_LOT_FEATURES の 1 行。"""
    st.subheader("条件を変えたら不良確率はどうなるか")
    st.caption(f"ロット {lot['LOT_ID']}（{lot['LINE_ID']}・{lot['RESIN']}）の条件を変えて、モデルで計算し直します")

    temp_dev = st.slider("金型温度のずれ（℃）", -10.0, 10.0, float(lot["MOLD_TEMP_DEV_C"]), 0.5)
    moisture = st.slider("樹脂の水分（%）", 0.0, 0.35, float(lot["RESIN_MOISTURE_PCT"] or 0.10), 0.01)
    days = st.slider("保全からの日数", 0, 60, int(lot["DAYS_SINCE_MAINTENANCE"]))

    params = [temp_dev, moisture, days, temp_dev, lot["LOT_ID"]]
    row = session.sql(PREDICT_SQL, params=params).collect()[0]
    after = _defect_probability(row["PROBA"])
    st.metric("条件を変えた後の不良確率", f"{after:.1%}", delta=f"{after - float(lot['DEFECT_PROBABILITY']):+.1%}",
              delta_color="inverse")
