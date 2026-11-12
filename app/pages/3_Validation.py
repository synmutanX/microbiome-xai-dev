"""Validation page: within-cohort AUROC, cross-cohort transfer matrix, and leave-one-study-out."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from mbxai.validate import roc_points

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import common  # noqa: E402
import nav  # noqa: E402
import style  # noqa: E402
import summaries  # noqa: E402

st.title("Run & validate")
st.caption("Cross-validated AUROC per cohort, how well models transfer between cohorts, and "
           "leave-one-study-out when there are more than two cohorts.")

cohorts = common.get_cohorts()
if cohorts is None:
    st.info("Load data on the Data page first.")
    st.stop()

c_model, c_repeats, c_prev, c_splits = st.columns(4)
with c_model:
    model = st.selectbox("Model", ["rf", "lasso"], key="val_model")
with c_repeats:
    repeats = st.number_input("CV repeats", min_value=1, value=3, key="val_repeats")
with c_prev:
    prev = st.slider("Min prevalence", 0.05, 0.5, 0.1, 0.05, key="val_prevalence")
with c_splits:
    splits = st.number_input("CV splits", min_value=2, max_value=10, value=5, key="val_splits")

if st.button("Run validation", key="val_run"):
    key = common.fingerprint()
    with st.spinner("Running cross-validation…"):
        result = common.run_validation_cached(key=key, model=model, n_splits=int(splits),
                                              n_repeats=int(repeats), min_prevalence=float(prev))
    st.session_state["validation"] = {"key": key, "result": result}

run = st.session_state.get("validation")
if run is None or run["key"] != common.fingerprint():
    st.stop()

within = run["result"]["within"]
by_name = {c.name: c for c in cohorts}

for name, d in within.items():
    st.markdown(summaries.validation_summary(name, d["auc_oof"], d["ci_low"], d["ci_high"]))
cols = st.columns(len(within))
for col, (name, d) in zip(cols, within.items()):
    with col:
        st.metric(f"{name} AUROC", style.fmt_dec2(d["auc_oof"]),
                  help=f"95% CI {style.fmt_dec2(d['ci_low'])}–{style.fmt_dec2(d['ci_high'])}")

st.subheader("Per-cohort summary")
table = pd.DataFrame([{"cohort": name, "auc": d["auc_oof"], "ci_low": d["ci_low"], "ci_high": d["ci_high"],
                       "auc_sd": d["auc_sd_fold"]} for name, d in within.items()])
with st.expander("Show per-cohort table"):
    st.dataframe(table.round(3), use_container_width=True, hide_index=True)

st.subheader("ROC curves")
fig = go.Figure()
for i, (name, d) in enumerate(within.items()):
    fpr, tpr = roc_points(by_name[name].y, d["oof_prob"])
    fig.add_trace(go.Scatter(x=fpr, y=tpr, mode="lines", name=f"{name} (AUC {d['auc_oof']:.2f})",
                             line={"color": style.CLUSTER_PALETTE[i % len(style.CLUSTER_PALETTE)]}))
fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="chance",
                         line={"color": style.UNCLEAR_COLOR, "dash": "dash"}))
fig.update_layout(xaxis_title="False positive rate", yaxis_title="True positive rate",
                  xaxis={"range": [0, 1]}, yaxis={"range": [0, 1]}, legend_title="cohort")
st.plotly_chart(fig, use_container_width=True)
common.how_to_read("roc")

mat = run["result"]["transfer"]
if mat is not None:
    st.subheader("Transfer matrix")
    fig = px.imshow(mat, text_auto=".2f", zmin=0.5, zmax=1.0, color_continuous_scale="RdBu_r", aspect="auto")
    st.plotly_chart(fig, use_container_width=True)
    common.how_to_read("transfer")
    with st.expander("Show transfer table"):
        st.dataframe(mat, use_container_width=True)
    st.caption("rows = training cohort, columns = test cohort; diagonal = within-cohort cross-validated AUROC")

loso = run["result"]["loso"]
if loso is not None:
    st.subheader("Leave-one-study-out")
    with st.expander("Show leave-one-study-out table"):
        st.dataframe(loso, use_container_width=True, hide_index=True)
    st.caption("trained on all other studies, tested on the held-out one")

nav.next_step_button(Path(__file__).name)
