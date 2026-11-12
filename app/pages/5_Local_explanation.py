"""Local explanation page: why THIS subject got its prediction, via a held-out SHAP waterfall."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import common  # noqa: E402
import nav  # noqa: E402
import style  # noqa: E402
import summaries  # noqa: E402

from mbxai.io import Cohort  # noqa: E402
from mbxai.local import LocalResult, waterfall_frame  # noqa: E402


def _filtered_ids(result: LocalResult, correct: pd.Series, picked_cohorts: list[str], true_sel: str,
                  pred_sel: str) -> list[str]:
    """Sample ids passing all active filters: cohort selection, true label and prediction correctness."""
    ids: list[str] = []
    for sid in result.prob.index:
        if str(result.cohort.loc[sid]) not in picked_cohorts:
            continue
        y = int(result.y.loc[sid])
        if true_sel == "cases" and y != 1:
            continue
        if true_sel == "controls" and y != 0:
            continue
        if pred_sel == "correct" and not bool(correct.loc[sid]):
            continue
        if pred_sel == "incorrect" and bool(correct.loc[sid]):
            continue
        ids.append(str(sid))
    return ids


def _default_subject_index(ids: list[str], result: LocalResult, correct: pd.Series) -> int:
    """Index of the previously chosen subject, else the best correct case (CLI rule), else 0."""
    prev = st.session_state.get("loc_subject")
    if prev is not None and prev not in ids:
        st.session_state.pop("loc_subject", None)  # stale selection: let the default take over
    if prev in ids:
        return ids.index(prev)
    best_cases = [s for s in ids if bool(correct.loc[s]) and int(result.y.loc[s]) == 1]
    if best_cases:
        return ids.index(str(result.prob.loc[best_cases].idxmax()))
    return 0


def _waterfall_figure(result: LocalResult, sid: str, top_n: int = 10) -> go.Figure:
    """Plotly waterfall for one subject: base value, per-taxon SHAP steps, model output as total."""
    wf = waterfall_frame(result, sid, top_n=top_n)
    fig = go.Figure(go.Waterfall(
        orientation="h",
        measure=["absolute"] + ["relative"] * len(wf) + ["total"],
        y=["base value"] + list(wf["taxon"]) + ["model output"],
        x=[wf.attrs["base_value"]] + list(wf["shap"]) + [0],
        increasing={"marker": {"color": style.CASE_COLOR}},
        decreasing={"marker": {"color": style.CONTROL_COLOR}},
        totals={"marker": {"color": style.INK_COLOR}},
    ))
    fig.update_layout(title=f"SHAP waterfall: {sid}", xaxis_title=result.output_space,
                      height=max(320, 30 * (len(wf) + 2)), margin=dict(t=42, b=10))
    return fig


def _true_label(cohorts: list[Cohort], result: LocalResult, sid: str) -> str:
    """The owning cohort object's own case/control label for a subject's true class."""
    c = next((x for x in cohorts if x.name == str(result.cohort.loc[sid])), None)
    if c is None:
        return "case" if int(result.y.loc[sid]) == 1 else "control"
    return c.case_label if int(result.y.loc[sid]) == 1 else c.control_label


def _case_label(cohorts: list[Cohort], result: LocalResult, sid: str) -> str:
    """The owning cohort object's own label for the case class (the summary's predicted class)."""
    c = next((x for x in cohorts if x.name == str(result.cohort.loc[sid])), None)
    return c.case_label if c is not None else "case"


cohorts = common.get_cohorts()
if cohorts is None:
    st.info("Load data on the Data page first.")
    st.stop()

st.title("Local explanation")
st.markdown(
    "Why did the model call *this* subject a case? Each subject's prediction is broken into per-taxon "
    "SHAP contributions from a model that did not see it."
)

c_model, c_scheme, c_k, c_trees = st.columns(4)
with c_model:
    model = st.selectbox("Model", ["rf", "lasso"], key="loc_model")
with c_scheme:
    scheme = st.selectbox("Scheme", ["auto", "lodo", "oof"], key="loc_scheme")
with c_k:
    k = st.number_input("Clusters k", 2, 8, 4, key="loc_k")
with c_trees:
    trees = st.number_input("RF trees", min_value=50, max_value=1000, value=300, step=50,
                            key="loc_n_estimators", help="CLI default is 500; lower is faster")
c_splits, c_correct, c_explainer = st.columns(3)
with c_splits:
    splits = st.number_input("CV splits (oof)", 2, 10, 5, key="loc_splits")
with c_correct:
    correct_only = st.checkbox("Explain correctly predicted subjects only", value=True, key="loc_correct_only",
                               help="The paper's default: PCA and subgroups are built on subjects the model "
                                    "called right")
with c_explainer:
    explainer = st.selectbox("SHAP explainer", ["path_dependent", "interventional"], key="loc_explainer",
                             help="path_dependent: library default (fast). interventional: the paper's "
                                  "setting — the held-out set is the SHAP background")

if st.button("Run held-out explanation", key="loc_run"):
    params = {"model": model, "scheme": scheme, "n_splits": int(splits), "seed": 42, "k": int(k),
              "top_n": 10, "n_boot": 50, "correct_only": bool(correct_only), "n_estimators": int(trees),
              "explainer": explainer}
    key = common.fingerprint()
    with st.spinner("Running held-out SHAP + PCA + clustering (the slow step)…"):
        common.run_local_cached(key=key, **params)
    st.session_state["last_local"] = {"key": key, "params": params}
    st.rerun()

run = st.session_state.get("last_local")
if not run or run["key"] != common.fingerprint():
    st.info("No run yet — set the options above and click **Run held-out explanation**.")
    st.stop()
with st.spinner("Loading the held-out explanation run…"):
    local = common.run_local_cached(key=run["key"], **run["params"])
result: LocalResult = local["result"]
correct: pd.Series = local["correct"]

c_coh, c_true, c_pred, c_sub = st.columns(4)
with c_coh:
    cohort_names = sorted({str(v) for v in result.cohort.unique()})
    picked = st.multiselect("Cohort", options=cohort_names, default=cohort_names, key="loc_cohorts")
with c_true:
    true_sel = st.selectbox("True label", ["All", "cases", "controls"], key="loc_true_label")
with c_pred:
    pred_sel = st.selectbox("Prediction", ["All", "correct", "incorrect"], key="loc_pred")
ids = _filtered_ids(result, correct, picked, true_sel, pred_sel)
if not ids:
    st.warning("No subjects match the current filters.")
    st.stop()
with c_sub:
    sid = st.selectbox("Subject", ids, index=_default_subject_index(ids, result, correct), key="loc_subject")

top_n = st.number_input("Taxa shown", min_value=5, max_value=30, value=10, key="loc_top_n",
                        help="Top contributing taxa in the waterfall (others pooled into one row)")

# plain-language summary first, then the numbers (SPEC_UI M10.5)
wf = waterfall_frame(result, sid, top_n=int(top_n))
up = wf[wf["shap"] > 0].sort_values("shap", ascending=False)["taxon"].head(3).tolist()
down = wf[wf["shap"] < 0].sort_values("shap")["taxon"].head(3).tolist()
st.markdown(summaries.local_summary(sid, float(result.prob.loc[sid]), _case_label(cohorts, result, sid),
                                    up, down))

c_prob, c_true_lab, c_fold, c_cohort = st.columns(4)
c_prob.metric("Predicted probability", style.fmt_pct(float(result.prob.loc[sid])))
c_true_lab.metric("True label", _true_label(cohorts, result, sid))
c_fold.metric("Held-out fold", str(result.fold.loc[sid]))
c_cohort.metric("Cohort", str(result.cohort.loc[sid]))

st.caption(
    f"SHAP values are in **{result.output_space}** space — probability for RF, log-odds for the L1-logistic. "
    "Every subject is explained by a model that did not see it (held-out fold above)."
)

st.plotly_chart(_waterfall_figure(result, sid, top_n=int(top_n)), use_container_width=True)
common.how_to_read("waterfall")
with st.expander("Show waterfall table"):
    tbl = wf.copy().rename(columns={"abundance": "abundance [%]"})
    tbl["abundance [%]"] = (tbl["abundance [%]"] * 100).round(4)
    st.dataframe(tbl[["taxon", "abundance [%]", "shap", "cumulative"]], use_container_width=True)

prev2 = st.session_state.get("loc_subject2")
if prev2 is not None and prev2 not in ids:
    st.session_state.pop("loc_subject2", None)  # stale comparison: reset to "(none)"
other = st.selectbox("Compare with… (optional)", [None] + ids, index=0, key="loc_subject2")
if other is not None:
    left, right = st.columns(2)
    with left:
        st.plotly_chart(_waterfall_figure(result, sid, top_n=int(top_n)), use_container_width=True)
        st.caption(f"predicted probability {style.fmt_pct(float(result.prob.loc[sid]))}")
    with right:
        st.plotly_chart(_waterfall_figure(result, str(other), top_n=int(top_n)), use_container_width=True)
        st.caption(f"predicted probability {style.fmt_pct(float(result.prob.loc[other]))}")

nav.next_step_button(Path(__file__).name)
