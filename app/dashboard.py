import sys
from pathlib import Path

import altair as alt
import joblib
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
from features import CHRONIC  # noqa: E402
from segments import build_segments  # noqa: E402

SCORING_YEAR = 2020
BLUE = "#257de0"

st.set_page_config(page_title="HMO Claims Intelligence", layout="wide")


@st.cache_resource(show_spinner="Preparing data and model (first run only)...")
def ensure_data():
    if not (ROOT / "models" / "cost_model.joblib").exists() or not (ROOT / "data" / "review_queue.csv").exists():
        import setup_data
        setup_data.main()
    return joblib.load(ROOT / "models" / "cost_model.joblib")


@st.cache_data(show_spinner="Scoring members...")
def load_members():
    bundle = ensure_data()
    df, _, _ = build_segments(SCORING_YEAR)
    df["predicted"] = bundle["model"].predict(df[bundle["features"]]).clip(min=0)
    df["high_risk"] = df.predicted >= bundle["high_risk_threshold"]
    df["conditions"] = df[list(CHRONIC)].apply(
        lambda r: ", ".join(c.replace("_", " ") for c in CHRONIC if r[c]), axis=1)
    return df


@st.cache_data
def load_queue():
    ensure_data()
    return pd.read_csv(ROOT / "data" / "review_queue.csv")


bundle = ensure_data()
members = load_members()
queue = load_queue()
flags_per_member = queue.groupby("patient").size()
members["open_flags"] = members.patient.map(flags_per_member).fillna(0).astype(int)

st.title("HMO Claims Intelligence")
st.caption(f"Synthetic data (Synthea). Members as of end {SCORING_YEAR}, cost predicted for {SCORING_YEAR + 1}. "
           f"Model {bundle['version']}, backtest MAE ${bundle['backtest']['mae']:,.0f}.")

overview, member_tab, queue_tab = st.tabs(["Overview", "Members", "Review queue"])

with overview:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Members", f"{len(members):,}")
    c2.metric(f"Predicted {SCORING_YEAR + 1} cost", f"${members.predicted.sum() / 1e6:,.1f}M")
    c3.metric("High-risk members", f"{members.high_risk.sum():,}",
              help="Top 10% of predicted cost on the training data")
    c4.metric("Records to review", f"{len(queue):,}", f"${queue.amount.sum() / 1e6:,.1f}M flagged",
              delta_color="off")

    by_seg = (members.groupby("segment")
              .agg(members=("patient", "size"), predicted=("predicted", "sum"),
                   per_member=("predicted", "mean"), high_risk=("high_risk", "sum"))
              .reset_index().sort_values("predicted", ascending=False))
    by_seg["share"] = by_seg.predicted / by_seg.predicted.sum()

    st.subheader("Predicted cost by segment")
    chart = (alt.Chart(by_seg)
             .mark_bar(color=BLUE, cornerRadiusEnd=4, height=22)
             .encode(x=alt.X("predicted:Q", title=f"Predicted {SCORING_YEAR + 1} cost", axis=alt.Axis(format="$,.0s")),
                     y=alt.Y("segment:N", sort="-x", title=None),
                     tooltip=[alt.Tooltip("segment:N"), alt.Tooltip("members:Q", title="Members"),
                              alt.Tooltip("predicted:Q", title="Predicted cost", format="$,.0f"),
                              alt.Tooltip("per_member:Q", title="Per member", format="$,.0f"),
                              alt.Tooltip("share:Q", title="Share of cost", format=".0%")])
             .properties(height=230))
    st.altair_chart(chart, use_container_width=True)
    st.dataframe(by_seg.rename(columns=str.title), hide_index=True, use_container_width=True,
                 column_config={"Predicted": st.column_config.NumberColumn(format="$%,.0f"),
                                "Per_Member": st.column_config.NumberColumn("Per member", format="$%,.0f"),
                                "Share": st.column_config.NumberColumn(format="percent"),
                                "High_Risk": st.column_config.NumberColumn("High risk")})

with member_tab:
    left, right = st.columns([3, 2])
    with left:
        segs = st.multiselect("Segment", sorted(members.segment.unique()))
        only_high = st.toggle("High-risk only")
        view = members[members.segment.isin(segs)] if segs else members
        if only_high:
            view = view[view.high_risk]
        view = view.sort_values("predicted", ascending=False)
        table = view.assign(member=view.patient.str[:8], sex=view.male.map({1: "M", 0: "F"}))[
            ["member", "age", "sex", "segment", "cost", "predicted", "high_risk", "open_flags"]]
        st.dataframe(table, hide_index=True, use_container_width=True, height=420,
                     column_config={"cost": st.column_config.NumberColumn(f"{SCORING_YEAR} cost", format="$%,.0f"),
                                    "predicted": st.column_config.NumberColumn("Predicted", format="$%,.0f"),
                                    "high_risk": "High risk", "open_flags": "Flags"})
    with right:
        choice = st.selectbox("Member detail", view.patient, format_func=lambda p: p[:8])
        if choice:
            m = members.set_index("patient").loc[choice]
            st.markdown(f"**{m.segment}** · {int(m.age)} y · {'male' if m.male else 'female'}")
            a, b = st.columns(2)
            a.metric(f"{SCORING_YEAR} cost", f"${m.cost:,.0f}")
            b.metric(f"Predicted {SCORING_YEAR + 1}", f"${m.predicted:,.0f}",
                     "high risk" if m.high_risk else None, delta_color="inverse")
            st.write(f"**Visits {SCORING_YEAR}:** {int(m.n_visits)} "
                     f"({int(m.n_emergency)} emergency, {int(m.n_inpatient)} inpatient)")
            st.write(f"**Chronic conditions:** {m.conditions or 'none'}")
            st.write(f"**Active medicines:** {int(m.n_active_meds)}")
            mflags = queue[queue.patient == choice]
            if len(mflags):
                st.write("**Review flags**")
                st.dataframe(mflags[["signals", "amount", "detail"]], hide_index=True, use_container_width=True,
                             column_config={"amount": st.column_config.NumberColumn(format="$%,.0f")})

with queue_tab:
    all_signals = sorted({s for row in queue.signals for s in row.split(", ")})
    picked = st.multiselect("Signals", all_signals)
    min_signals = st.slider("Minimum number of signals", 1, int(queue.n_signals.max()), 1)
    q = queue[queue.n_signals >= min_signals]
    if picked:
        q = q[q.signals.apply(lambda s: any(p in s.split(", ") for p in picked))]
    st.write(f"{len(q):,} records · ${q.amount.sum():,.0f}")
    st.dataframe(q.assign(member=q.patient.str[:8])[["record_type", "member", "signals", "n_signals", "amount", "detail"]],
                 hide_index=True, use_container_width=True, height=480,
                 column_config={"amount": st.column_config.NumberColumn(format="$%,.0f"),
                                "n_signals": "Signals (n)"})
    st.download_button("Download CSV", q.to_csv(index=False), "review_queue.csv", "text/csv")
