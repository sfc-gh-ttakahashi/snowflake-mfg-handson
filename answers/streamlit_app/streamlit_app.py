"""Part 3 正解例: 未検査ロットの不良リスクから、対処の依頼までを進める Streamlit in Snowflake のアプリ。

画面は品質担当の業務の順に 4 つのタブに分ける。
1. リスク一覧: 不良確率のしきい値で絞り、危ないロットを見る
2. 要因: ロットごとの要因と、ライン・材料ロット単位でまとめて対処できる対象を見る
3. 対処: 推奨の対処を選び、依頼文を作って依頼する（依頼文は AI_COMPLETE で整えられる）
4. 対処の状況: 依頼した対処の状況を更新する

前提: setup.sql、Part 1・Part 2 の正解例、answers/streamlit_app/risk_factors.sql を実行済みであること
"""
import datetime as dt
import json

import pandas as pd
import streamlit as st

DB = "MFG_HANDSON_DB"
PREDICTIONS = f"{DB}.ML.LOT_DEFECT_PREDICTIONS"
FEATURES = f"{DB}.DEV.FCT_LOT_FEATURES"
FACTORS = f"{DB}.ML.LOT_RISK_FACTORS"
CATALOG = f"{DB}.ML.ACTION_CATALOG"
REQUESTS = f"{DB}.ML.ACTION_REQUESTS"
# 依頼文を整える AI のモデル。使えるモデルはリージョンとアカウントの設定で変わる
AI_MODEL = "claude-sonnet-4-5"
STATUSES = ["未着手", "対応中", "完了"]
LEVEL_LABELS = {"LINE": "ライン", "MATERIAL_LOT": "材料ロット", "LOT": "ロット"}

st.set_page_config(page_title="未検査ロットの不良リスクと対処", layout="wide")
st.title("未検査ロットの不良リスクと対処")

session = st.connection("snowflake").session()


@st.cache_data(ttl=600)
def load_lots() -> pd.DataFrame:
    return session.sql(f"""
        SELECT p.lot_id, p.production_date, p.line_id, p.product_id, f.resin, f.material_lot, p.defect_probability
        FROM {PREDICTIONS} AS p
        JOIN {FEATURES} AS f ON f.lot_id = p.lot_id
    """).to_pandas()


@st.cache_data(ttl=600)
def load_factors() -> pd.DataFrame:
    return session.sql(
        f"SELECT lot_id, factor, factor_label, evidence, defect_probability FROM {FACTORS}"
    ).to_pandas()


@st.cache_data(ttl=600)
def load_groups(threshold: float) -> pd.DataFrame:
    """同じ要因のロットを、ライン（金型温度・保全）または材料ロット（水分）ごとにまとめる。"""
    return session.sql(f"""
        WITH f AS (
            SELECT r.factor, r.factor_label, r.line_id, r.material_lot, r.defect_probability,
                   x.mold_temp_dev_c, x.resin_moisture_pct, x.days_since_maintenance
            FROM {FACTORS} AS r
            JOIN {FEATURES} AS x ON x.lot_id = r.lot_id
            WHERE r.defect_probability >= ?
        )
        SELECT
            factor,
            factor_label,
            IFF(factor = 'MOISTURE', 'MATERIAL_LOT', 'LINE')      AS target_level,
            IFF(factor = 'MOISTURE', material_lot, line_id)      AS target_id,
            COUNT(*)                                             AS n_lots,
            AVG(defect_probability)                              AS avg_prob,
            CASE factor
                WHEN 'MOLD_TEMP' THEN '金型温度が目標から平均 ' || TO_VARCHAR(ROUND(AVG(ABS(mold_temp_dev_c)), 1)) || '℃ ずれています'
                WHEN 'MOISTURE'  THEN '樹脂の水分が平均 ' || TO_VARCHAR(ROUND(AVG(resin_moisture_pct), 3)) || '% あります'
                ELSE '前回の保全から平均 ' || TO_VARCHAR(ROUND(AVG(days_since_maintenance))) || ' 日たっています'
            END                                                  AS evidence
        FROM f
        GROUP BY factor, factor_label, target_level, target_id
        ORDER BY n_lots DESC
    """, params=[threshold]).to_pandas()


@st.cache_data(ttl=3600)
def load_catalog() -> pd.DataFrame:
    return session.sql(f"SELECT * FROM {CATALOG} ORDER BY action_id").to_pandas()


def load_requests() -> pd.DataFrame:
    return session.sql(f"""
        SELECT r.request_id, r.status, c.action_name, r.target_level, r.target_id, r.lot_count,
               r.owner_team, r.due_date, r.request_text, r.created_by, r.created_at
        FROM {REQUESTS} AS r
        JOIN {CATALOG} AS c ON c.action_id = r.action_id
        ORDER BY r.created_at DESC
    """).to_pandas()


lots = load_lots()
threshold = st.slider("不良確率のしきい値（この値以上のロットを対象にする）", 0.0, 1.0, 0.3, 0.05)
risky = lots[lots["DEFECT_PROBABILITY"] >= threshold].sort_values("DEFECT_PROBABILITY", ascending=False)
factors = load_factors()
risky_factors = factors[factors["LOT_ID"].isin(risky["LOT_ID"])]

tab_risk, tab_cause, tab_action, tab_status = st.tabs(["1. リスク一覧", "2. 要因", "3. 対処", "4. 対処の状況"])

# ---- 1. リスク一覧 ----
with tab_risk:
    with st.container(horizontal=True):
        st.metric("未検査ロット数", f"{len(lots):,}", border=True)
        st.metric(f"不良確率 {threshold:.2f} 以上", f"{len(risky):,}", border=True)
        st.metric("対象ロットの平均不良確率", f"{risky['DEFECT_PROBABILITY'].mean():.1%}" if len(risky) else "-", border=True)
    left, right = st.columns([2, 1])
    with left:
        st.dataframe(
            risky,
            hide_index=True,
            column_config={
                "LOT_ID": "ロット ID",
                "PRODUCTION_DATE": st.column_config.DateColumn("生産日"),
                "LINE_ID": "ライン",
                "PRODUCT_ID": "製品",
                "RESIN": "樹脂",
                "MATERIAL_LOT": "材料ロット",
                "DEFECT_PROBABILITY": st.column_config.ProgressColumn("不良確率", format="percent", min_value=0, max_value=1),
            },
        )
    with right:
        by_line = risky.groupby("LINE_ID", as_index=False).size().rename(columns={"size": "LOTS"})
        st.bar_chart(by_line, x="LINE_ID", y="LOTS", x_label="ライン", y_label="対象ロット数")

# ---- 2. 要因 ----
groups = load_groups(threshold)
with tab_cause:
    st.subheader("まとめて対処できる対象")
    st.caption("同じ要因のロットを、金型温度・保全はラインごと、樹脂の水分は材料ロットごとにまとめています")
    st.dataframe(
        groups.assign(TARGET_LEVEL=groups["TARGET_LEVEL"].map(LEVEL_LABELS)).drop(columns=["FACTOR"]),
        hide_index=True,
        column_config={
            "FACTOR_LABEL": "要因",
            "TARGET_LEVEL": "単位",
            "TARGET_ID": "対象",
            "N_LOTS": "ロット数",
            "AVG_PROB": st.column_config.NumberColumn("平均不良確率", format="percent"),
            "EVIDENCE": "根拠",
        },
    )
    st.subheader("ロットごとの要因")
    lot_view = (
        risky_factors.groupby("LOT_ID", as_index=False)
        .agg(FACTORS=("FACTOR_LABEL", "・".join), EVIDENCE=("EVIDENCE", "、".join), PROB=("DEFECT_PROBABILITY", "max"))
        .sort_values("PROB", ascending=False)
    )
    no_factor = len(risky) - len(lot_view)
    st.dataframe(lot_view, hide_index=True, column_config={
        "LOT_ID": "ロット ID", "FACTORS": "要因", "EVIDENCE": "根拠",
        "PROB": st.column_config.NumberColumn("不良確率", format="percent"),
    })
    if no_factor > 0:
        st.info(f"しきい値以上のロットのうち {no_factor} 件は、判定の基準に当てはまる要因がありません。全数検査などロット単位の対処を検討してください。")

# ---- 3. 対処 ----
catalog = load_catalog()
with tab_action:
    scope = st.segmented_control("対処の単位", ["まとめて対処する（ライン・材料ロット）", "ロットごとに対処する"],
                                 default="まとめて対処する（ライン・材料ロット）")
    if scope == "ロットごとに対処する":
        lot_id = st.selectbox("ロット", risky["LOT_ID"].tolist(), index=None, placeholder="ロットを選ぶ")
        target = None
        if lot_id:
            row = risky[risky["LOT_ID"] == lot_id].iloc[0]
            evidence = "、".join(risky_factors.loc[risky_factors["LOT_ID"] == lot_id, "EVIDENCE"]) or "判定の基準に当てはまる要因はありません"
            target = {"factor": "COMMON", "level": "LOT", "id": lot_id, "n_lots": 1,
                      "avg_prob": float(row["DEFECT_PROBABILITY"]), "evidence": evidence}
    else:
        labels = [f"{r.FACTOR_LABEL}｜{LEVEL_LABELS[r.TARGET_LEVEL]} {r.TARGET_ID}（{r.N_LOTS} 件）" for r in groups.itertuples()]
        picked = st.selectbox("対象", labels, index=None, placeholder="要因と対象を選ぶ")
        target = None
        if picked:
            g = groups.iloc[labels.index(picked)]
            target = {"factor": g["FACTOR"], "level": g["TARGET_LEVEL"], "id": g["TARGET_ID"], "n_lots": int(g["N_LOTS"]),
                      "avg_prob": float(g["AVG_PROB"]), "evidence": g["EVIDENCE"]}

    if target:
        options = catalog[catalog["FACTOR"] == target["factor"]]
        action_name = st.selectbox("推奨の対処", options["ACTION_NAME"].tolist())
        action = options[options["ACTION_NAME"] == action_name].iloc[0]
        with st.container(horizontal=True):
            owner = st.text_input("依頼先", value=action["OWNER_TEAM"])
            due = st.date_input("期限", value=dt.date.today() + dt.timedelta(days=3))
        draft = action["REQUEST_TEMPLATE"].format(
            target=target["id"], n_lots=target["n_lots"], avg_prob=f"{target['avg_prob']:.0%}", evidence=target["evidence"],
        )
        key = f"text_{action['ACTION_ID']}_{target['id']}"
        if key not in st.session_state:
            st.session_state[key] = draft
        if st.button("AI で依頼文を整える", icon=":material/auto_awesome:"):
            prompt = (
                "次の依頼文を、射出成形工場の社内向けの丁寧で簡潔な依頼文に整えてください。"
                "事実と数値は変えず、依頼文だけを出力してください。\n\n" + draft
            )
            # 入力値は SQL に埋め込まず、パラメータで渡す
            raw = session.sql("SELECT AI_COMPLETE(?, ?)", params=[AI_MODEL, prompt]).collect()[0][0]
            # 戻り値は引用符付きの JSON 文字列で返ることがあるので、その場合は読み直す
            st.session_state[key] = json.loads(raw) if raw.startswith('"') else raw
        text = st.text_area("依頼文（保存する前に内容を確認して直す）", key=key, height=140)
        if st.button("依頼する", type="primary"):
            session.sql(
                f"""INSERT INTO {REQUESTS} (action_id, target_level, target_id, lot_count, owner_team, due_date, request_text, created_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                params=[action["ACTION_ID"], target["level"], target["id"], target["n_lots"], owner, due, text,
                        st.user.get("user_name") or "unknown"],
            ).collect()
            st.success(f"{owner} に「{action_name}」を依頼しました。4. 対処の状況 で確認できます。")

# ---- 4. 対処の状況 ----
with tab_status:
    requests = load_requests()
    if requests.empty:
        st.info("まだ依頼はありません。3. 対処 から依頼してください。")
    else:
        edited = st.data_editor(
            requests,
            hide_index=True,
            disabled=[c for c in requests.columns if c != "STATUS"],
            column_config={
                "REQUEST_ID": None,
                "STATUS": st.column_config.SelectboxColumn("状況", options=STATUSES, required=True),
                "ACTION_NAME": "対処", "TARGET_LEVEL": "単位", "TARGET_ID": "対象", "LOT_COUNT": "ロット数",
                "OWNER_TEAM": "依頼先", "DUE_DATE": st.column_config.DateColumn("期限"), "REQUEST_TEXT": "依頼文",
                "CREATED_BY": "依頼者", "CREATED_AT": st.column_config.DatetimeColumn("依頼日時"),
            },
        )
        changed = edited[edited["STATUS"] != requests["STATUS"]]
        if st.button("状況を保存", disabled=changed.empty):
            for r in changed.itertuples():
                session.sql(f"UPDATE {REQUESTS} SET status = ? WHERE request_id = ?", params=[r.STATUS, r.REQUEST_ID]).collect()
            st.success(f"{len(changed)} 件の状況を更新しました。")
            st.rerun()
