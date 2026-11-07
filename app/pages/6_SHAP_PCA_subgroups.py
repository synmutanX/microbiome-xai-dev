"""SHAP-PCA subgroups: abundance vs SHAP PCA side by side, loading arrows, elbow and case re-clustering."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from mbxai.io import Cohort
from mbxai.local import LocalResult, PCAResult

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import common  # noqa: E402

CASE_RED, CTRL_BLUE, CONTROL_GREY = "#d03b3b", "#1c5cab", "#c8c7c3"
INK = "#52514e"
CYCLE = ["#2a78d6", "#eb6834", "#1baf7a", "#8e44ad", "#e67e22"]

ColourPlan = tuple[pd.Series | None, pd.Series | None, dict[str, str], set[str]]


def _cycle(palette: list[str], labels: list[str]) -> dict[str, str]:
    """One colour per label, cycling through `palette` when there are more labels than colours."""
    return {lab: palette[i % len(palette)] for i, lab in enumerate(labels)}


def _short_taxon(name: str) -> str:
    """Short annotation label: the last `s__` token of the lineage if present, else the last 24 characters."""
    tokens = [tok.strip() for tok in str(name).replace("|", ";").split(";")]
    species = [tok for tok in tokens if tok.startswith("s__")]
    return species[-1] if species else str(name)[-24:]


def _axis_limit(*matrices: pd.DataFrame) -> float:
    """Symmetric axis limit for one PCA panel: 1.1x the largest absolute score (arrow tips stay inside)."""
    span = max(float(np.abs(m.to_numpy()).max()) for m in matrices)
    return 1.1 * span if span > 0 else 1.0


def _label_values(result: LocalResult, cohorts: list[Cohort],
                  score_index: pd.Index) -> tuple[pd.Series, dict[str, str]]:
    """Per-sample case/control label using each cohort's own wording, plus a colour per label."""
    label_of: dict[tuple[str, int], str] = {}
    colour_of: dict[str, str] = {}
    for c in cohorts:
        label_of[(c.name, 1)] = c.case_label
        label_of[(c.name, 0)] = c.control_label
        colour_of.setdefault(c.case_label, CASE_RED)
        colour_of.setdefault(c.control_label, CTRL_BLUE)
    values = pd.Series([label_of[(str(result.cohort.loc[i]), int(result.y.loc[i]))] for i in score_index],
                       index=score_index)
    return values, colour_of


def _cluster_values(clusters: pd.Series,
                    score_index: pd.Index) -> tuple[pd.Series, dict[str, str], set[str]]:
    """Case points as "cluster i" categories, controls as grey "control"; only clusters get a legend entry."""
    names = {int(c): f"cluster {int(c)}" for c in sorted(clusters.unique())}
    values = pd.Series([names[int(clusters.loc[i])] if i in clusters.index else "control" for i in score_index],
                       index=score_index)
    colour_of = {names[k]: CYCLE[j % len(CYCLE)] for j, k in enumerate(sorted(names))}
    colour_of["control"] = CONTROL_GREY
    return values, colour_of, set(names.values())


def _meta_values(meta: pd.DataFrame, col: str, score_index: pd.Index) -> pd.Series:
    """Metadata column as string categories with NaN mapped to "missing", aligned to the PCA rows."""
    raw = meta.reindex(score_index)[col] if col in meta.columns else pd.Series(pd.NA, index=score_index)
    return raw.map(lambda v: "missing" if pd.isna(v) else str(v))


def _colour_mode(colour_by: str, result: LocalResult, cohorts: list[Cohort], meta: pd.DataFrame,
                 meta_cols: list[str], clusters: pd.Series, score_index: pd.Index) -> ColourPlan:
    """Colour plan for the PCA points: (continuous series, categorical series, colour map, legend names)."""
    if colour_by == "predicted probability":
        return result.prob.reindex(score_index), None, {}, set()
    if colour_by == "true label":
        values, colour_of = _label_values(result, cohorts, score_index)
    elif colour_by == "cohort":
        values = result.cohort.reindex(score_index).astype(str)
        colour_of = _cycle(CYCLE, sorted(values.unique()))
    elif colour_by == "cluster":
        values, colour_of, legend = _cluster_values(clusters, score_index)
        return None, values, colour_of, legend
    elif colour_by in meta_cols:
        values = _meta_values(meta, colour_by, score_index)
        colour_of = _cycle(CYCLE, sorted(values.unique()))
    else:
        raise ValueError(f"unknown colour mode '{colour_by}'")
    return None, values, colour_of, set(values.unique())


def _add_points(fig: go.Figure, col: int, pcr: PCAResult, continuous: pd.Series | None,
                values: pd.Series | None, colour_of: dict[str, str], legend_names: set[str],
                show_legend: bool) -> None:
    """One scatter panel: traces per category (legend in the left panel only) or one continuous trace."""
    xs, ys = pcr.scores.iloc[:, 0], pcr.scores.iloc[:, 1]
    if continuous is not None:
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", showlegend=False,
                                 marker={"color": continuous, "colorscale": "Viridis", "cmin": 0.0, "cmax": 1.0,
                                         "showscale": show_legend,
                                         "colorbar": {"title": {"text": "P(case)", "side": "right"}}}),
                      row=1, col=col)
        return
    for name in values.unique():
        label = str(name)
        mask = values == name
        fig.add_trace(go.Scatter(x=xs[mask], y=ys[mask], mode="markers", name=label, legendgroup=label,
                                 showlegend=show_legend and label in legend_names,
                                 marker={"color": colour_of[label], "size": 7, "opacity": 0.85}),
                      row=1, col=col)


def _add_arrows(fig: go.Figure, col: int, pcr: PCAResult, n_arrows: int, lim: float) -> None:
    """Arrows from the origin to the top-N loadings (|PC1| + |PC2|), scaled into the panel, plus a
    hoverable tip marker per loading and its label pushed radially outward."""
    if n_arrows <= 0:
        return
    load = pcr.loadings.iloc[:, :2]
    span = float(load.abs().to_numpy().max())
    if span <= 0:
        return
    scale = 0.4 * lim / span
    xref, yref = ("x", "y") if col == 1 else ("x2", "y2")
    top = (load.assign(rank=load.iloc[:, 0].abs() + load.iloc[:, 1].abs())
           .sort_values("rank", ascending=False).head(n_arrows))
    fig.add_trace(go.Scatter(
        x=top.iloc[:, 0] * scale, y=top.iloc[:, 1] * scale, mode="markers", showlegend=False,
        hoverinfo="text",
        text=[f"{_short_taxon(name)} (PC1 {row.iloc[0]:+.2f}, PC2 {row.iloc[1]:+.2f})"
              for name, row in top.iterrows()],
        marker={"size": 7, "symbol": "x", "color": INK, "opacity": 0.6}), row=1, col=col)
    for name, row in top.iterrows():
        tip_x, tip_y = float(row.iloc[0]) * scale, float(row.iloc[1]) * scale
        # tail at the DATA origin (axref/ayref make ax/ay data coords, not pixel offsets); the text is
        # pushed 15% beyond the tip so neighbouring labels separate instead of stacking on the tips
        fig.add_annotation(x=1.15 * tip_x, y=1.15 * tip_y, ax=0, ay=0, axref=xref, ayref=yref,
                           xref=xref, yref=yref, showarrow=True, arrowhead=2, arrowcolor=INK,
                           text=_short_taxon(name), font={"size": 9})


def _elbow_figure(elbow: pd.DataFrame) -> go.Figure:
    """Inertia (left axis) and silhouette (right axis, undefined at k = 1) for each candidate k."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(elbow.index), y=elbow["inertia"], mode="lines+markers", name="inertia",
                             marker={"color": CYCLE[0]}))
    fig.add_trace(go.Scatter(x=list(elbow.index), y=elbow["silhouette"], mode="lines+markers", name="silhouette",
                             yaxis="y2", marker={"color": CYCLE[1]}))
    fig.update_layout(xaxis={"title": "k", "dtick": 1}, yaxis={"title": "inertia"},
                      yaxis2={"overlaying": "y", "side": "right", "title": "silhouette (k ≥ 2)"},
                      height=380, legend={"orientation": "h"})
    return fig


def _cluster_figure(scores: pd.DataFrame, clusters: pd.Series, k: int, lim: float) -> go.Figure:
    """Dedicated SHAP-PCA scatter of the re-clustered case subgroups; controls are grey background points."""
    values, colour_of, legend_names = _cluster_values(clusters, scores.index)
    fig = go.Figure()
    for name in values.unique():
        label = str(name)
        mask = values == name
        fig.add_trace(go.Scatter(x=scores.iloc[:, 0][mask], y=scores.iloc[:, 1][mask], mode="markers",
                                 name=label, legendgroup=label, showlegend=label in legend_names,
                                 marker={"color": colour_of[label], "size": 8, "opacity": 0.85}))
    fig.update_layout(title=f"Case clusters on SHAP-PCA (k={k})",
                      xaxis={"title": "PC1", "range": [-lim, lim]},
                      yaxis={"title": "PC2", "range": [-lim, lim]}, height=460)
    return fig


def _pca_pair_figure(apca: PCAResult, spca: PCAResult, plan: ColourPlan, n_arrows: int,
                     colour_by: str, titles: list[str]) -> go.Figure:
    """The side-by-side abundance/SHAP PCA figure: per-panel axis limits, coloured points, loading arrows."""
    continuous, values, colour_of, legend_names = plan
    lim_abun, lim_shap = _axis_limit(apca.scores), _axis_limit(spca.scores)
    fig = make_subplots(rows=1, cols=2, subplot_titles=titles)
    _add_points(fig, 1, apca, continuous, values, colour_of, legend_names, show_legend=True)
    _add_points(fig, 2, spca, continuous, values, colour_of, legend_names, show_legend=False)
    fig.update_xaxes(range=[-lim_abun, lim_abun], row=1, col=1)
    fig.update_yaxes(range=[-lim_abun, lim_abun], row=1, col=1)
    fig.update_xaxes(range=[-lim_shap, lim_shap], row=1, col=2)
    fig.update_yaxes(range=[-lim_shap, lim_shap], row=1, col=2)
    fig.update_xaxes(title_text=f"PC1 ({apca.explained_variance_ratio[0]:.0%})", row=1, col=1)
    fig.update_yaxes(title_text=f"PC2 ({apca.explained_variance_ratio[1]:.0%})", row=1, col=1)
    fig.update_xaxes(title_text=f"PC1 ({spca.explained_variance_ratio[0]:.0%})", row=1, col=2)
    fig.update_yaxes(title_text=f"PC2 ({spca.explained_variance_ratio[1]:.0%})", row=1, col=2)
    _add_arrows(fig, 1, apca, n_arrows, lim_abun)
    _add_arrows(fig, 2, spca, n_arrows, lim_shap)
    fig.update_layout(height=470, legend={"title": {"text": colour_by}})
    return fig


def _stability_text(stab: dict) -> str:
    """The bootstrap-stability sentence under a cluster summary."""
    return (f"**Bootstrap stability (adjusted Rand index over {stab['n_boot']} re-clusterings): "
            f"mean {stab['mean_ari']:.2f}, min {stab['min_ari']:.2f} — 1 = the same clusters every time, "
            f"0 = random**")


cohorts = common.get_cohorts()
if cohorts is None:
    st.info("Load data on the Data page first.")
    st.stop()

run = st.session_state.get("last_local")
if run is None or run["key"] != common.fingerprint():
    st.info("Run a held-out explanation on the **Local explanation** page first.")
    st.stop()

with st.spinner("Loading the held-out explanation run…"):
    local = common.run_local_cached(key=run["key"], **run["params"])
result: LocalResult = local["result"]

st.title("PCA: abundance vs SHAP")
st.caption("Unscaled PCA as in the paper")
st.caption("case-subject clustering on PC1/PC2; k=4 is the paper's default")
st.caption(f"SHAP values are in **{result.output_space}** space (probability for RF / log-odds for the L1-logistic)")

st.header("Model transfer diagnostics")
st.caption("Held-out AUROC per fold, and the fraction predicted as case per cohort (threshold prob > 0.5)")
st.dataframe(local["fold_metrics"], use_container_width=True)
st.dataframe(local["cohort_metrics"], use_container_width=True)
if local["transfer"]["warn"]:
    st.warning(local["transfer"]["message"] + " — the PCA maps below may separate cohorts, not disease subgroups.")

per_cohort_mode = st.toggle("Per-cohort PCA & clustering", value=False, key="pca_per_cohort",
                            help="Run PCA and k-means within each cohort — pooled PCA of a non-transferring "
                                 "model can produce clusters that only separate cohorts")
if per_cohort_mode:
    with st.spinner("Recomputing the run with PCA and clustering inside each cohort…"):
        local = common.run_local_cached(key=run["key"], **dict(run["params"], per_cohort=True))
    st.caption("Per-cohort mode recomputes the run; clusters are within-cohort by construction, so the "
               "cluster x cohort confounding check does not apply here.")
elif local["cluster_confounding"] is not None:
    conf = local["cluster_confounding"]
    if conf["confounded"]:
        st.warning("Cluster membership is strongly associated with cohort — " + conf["reason"])
        if (st.session_state.get("data_source") or {}).get("kind") == "demo":
            st.info("Expected on the demo data: the simulated cohorts have strong baseline differences, "
                    "so pooled SHAP-PCA separates cohorts — not a bug. Per-cohort mode shows subgroups "
                    "within each cohort.")
            st.button("Switch to per-cohort mode", key="demo_per_cohort",
                      on_click=lambda: st.session_state.update({"pca_per_cohort": True}))
    st.dataframe(conf["crosstab"], use_container_width=True)
    st.caption("cluster x cohort composition")

meta = pd.concat([c.meta for c in cohorts])
meta_cols = sorted(set(meta.columns)) if not meta.empty else []
options = ["true label", "predicted probability", "cohort", "cluster"] + meta_cols
if st.session_state.get("pca_colour") not in options:
    st.session_state["pca_colour"] = "true label"  # a stale metadata column from other data

rc_state = st.session_state.get("reclustered")
fresh = (rc_state is not None and rc_state["key"] == run["key"]
         and bool(rc_state.get("per_cohort", False)) == per_cohort_mode)

if per_cohort_mode:
    runs: dict = local["per_cohort_runs"]
    names = sorted(runs)
    colour_by = st.selectbox("Colour by", options, key="pca_colour")
    n_arrows = st.number_input("Loading arrows per panel", min_value=0, max_value=20, value=5, key="pca_arrows")
    for name, tab in zip(names, st.tabs(names)):
        with tab:
            crun = runs[name]
            shown = rc_state["runs"][name] if fresh else crun
            clusters = shown["clusters"]
            c_spca, c_apca = crun["shap_pca"], crun["abundance_pca"]
            lim_shap = _axis_limit(c_spca.scores)
            plan = _colour_mode(colour_by, result, cohorts, meta, meta_cols, clusters, c_spca.scores.index)
            fig = _pca_pair_figure(c_apca, c_spca, plan, int(n_arrows), colour_by,
                                   [f"PCA of abundance (log10) — {name}", f"PCA of SHAP values — {name}"])
            st.plotly_chart(fig, use_container_width=True)
            st.plotly_chart(_elbow_figure(crun["elbow"]), use_container_width=True)
            st.caption("pick k at the elbow of the inertia curve; silhouette near 1 = well-separated clusters")
            k_used = int(rc_state["k"]) if fresh else int(run["params"]["k"])
            st.plotly_chart(_cluster_figure(c_spca.scores, clusters, k_used, lim_shap), use_container_width=True)
            st.dataframe(shown["cluster_summary"])
            st.markdown(_stability_text(shown["cluster_stability"]))
            st.caption("Bootstrap re-clusterings check how reproducible the case subgroups are.")
    kk = st.slider("k (case clusters)", 2, 8, int(run["params"]["k"]), key="pca_k")
    if st.button("Re-cluster case subjects (all cohorts)", key="pca_cluster"):
        p = run["params"]
        with st.spinner("Re-clustering case subjects within each cohort…"):
            runs_new = common.recluster_cached(key=run["key"], model=p["model"], scheme=p["scheme"],
                                               n_splits=p["n_splits"], seed=p["seed"],
                                               correct_only=p["correct_only"], k=int(kk), run_k=int(p["k"]),
                                               top_n=p["top_n"], n_estimators=p["n_estimators"],
                                               explainer=p.get("explainer", "path_dependent"), per_cohort=True)
        st.session_state["reclustered"] = {"key": run["key"], "per_cohort": True, "k": int(kk),
                                           "runs": runs_new}
        st.rerun()
else:
    spca, apca = local["shap_pca"], local["abundance_pca"]
    clusters = rc_state["clusters"] if fresh else local["clusters"]
    st.header("Side-by-side PCA")
    colour_by = st.selectbox("Colour by", options, key="pca_colour")
    n_arrows = st.number_input("Loading arrows per panel", min_value=0, max_value=20, value=5, key="pca_arrows")
    lim_shap = _axis_limit(spca.scores)
    plan = _colour_mode(colour_by, result, cohorts, meta, meta_cols, clusters, spca.scores.index)
    st.plotly_chart(_pca_pair_figure(apca, spca, plan, int(n_arrows), colour_by,
                                     ["PCA of abundance (log10)", "PCA of SHAP values"]),
                    use_container_width=True)

    st.header("Choosing k")
    st.plotly_chart(_elbow_figure(local["elbow"]), use_container_width=True)
    st.caption("pick k at the elbow of the inertia curve; silhouette near 1 = well-separated clusters")

    st.header("Case subgroups")
    kk = st.slider("k (case clusters)", 2, 8, int(run["params"]["k"]), key="pca_k")
    if st.button("Re-cluster case subjects", key="pca_cluster"):
        p = run["params"]
        with st.spinner("Re-clustering case subjects…"):
            rc_new = common.recluster_cached(key=run["key"], model=p["model"], scheme=p["scheme"],
                                             n_splits=p["n_splits"], seed=p["seed"],
                                             correct_only=p["correct_only"], k=int(kk), run_k=int(p["k"]),
                                             top_n=p["top_n"], n_estimators=p["n_estimators"],
                                             explainer=p.get("explainer", "path_dependent"), per_cohort=False)
        st.session_state["reclustered"] = {"key": run["key"], "per_cohort": False, "k": int(kk),
                                           "clusters": rc_new["clusters"],
                                           "cluster_summary": rc_new["cluster_summary"],
                                           "cluster_stability": rc_new["cluster_stability"]}
        st.rerun()

    if fresh:
        st.plotly_chart(_cluster_figure(spca.scores, rc_state["clusters"], int(rc_state["k"]), lim_shap),
                        use_container_width=True)
        st.dataframe(rc_state["cluster_summary"])
        st.markdown(_stability_text(rc_state["cluster_stability"]))
        st.caption("Bootstrap re-clusterings check how reproducible the case subgroups are.")
