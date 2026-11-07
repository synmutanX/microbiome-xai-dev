"""Shared UI wiring for the mbxai web app.

This is the ONLY module shared by the pages. It contains no statistics and no ML logic: every
heavy computation is delegated to `mbxai.service`, which guarantees leakage-free (held-out)
explanations. Cohorts are registered under a fingerprint of their DATA so the cached runners
below can be keyed on that fingerprint plus plain parameters (the SPEC performance requirement).
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))  # lets `streamlit run` and AppTest both import this module

from mbxai import service  # noqa: E402
from mbxai.io import Cohort  # noqa: E402
from mbxai.local import LocalResult, cluster_cases, cluster_stability, describe_clusters  # noqa: E402

ROOT = APP_DIR.parent

# Cohorts by data fingerprint. Only the current key is needed; old entries may linger in-process
# (a few lists of DataFrames per session), which is acceptable and keeps the cached runners simple.
_COHORT_STORE: dict[str, list[Cohort]] = {}

# Fixed analysis knobs shared by all runners (the configs' defaults); the app never exposes more.
_MIN_PREVALENCE = 0.1
_TRANSFORM = "log"


def _fingerprint(cohorts: list[Cohort]) -> str:
    """Deterministic fingerprint of the DATA ONLY: X and y, sample ids included."""
    xh = int(pd.util.hash_pandas_object(pd.concat([c.X for c in cohorts]), index=True).sum())
    yh = int(pd.util.hash_pandas_object(pd.concat([c.y for c in cohorts]), index=True).sum())
    return f"n{len(cohorts)}-x{xh & 0xFFFF:04x}{(xh >> 16) & 0xFFFFFFFF:08x}-y{yh & 0xFFFF:04x}{(yh >> 16) & 0xFFFFFFFF:08x}"


def set_cohorts(cohorts: list[Cohort], source: dict) -> str:
    """Register cohorts under their data fingerprint, record the source, and return the fingerprint key."""
    key = _fingerprint(cohorts)
    _COHORT_STORE[key] = cohorts
    st.session_state["cohorts"] = cohorts
    st.session_state["data_source"] = {**source, "key": key}
    st.session_state["data_key"] = key
    return key


def get_cohorts() -> list[Cohort] | None:
    """The cohorts loaded in this session, or None."""
    return st.session_state.get("cohorts")


def fingerprint() -> str | None:
    """Fingerprint of the currently loaded data, or None before any load."""
    return st.session_state.get("data_key")


def fresh_work_dir() -> Path:
    """A fresh per-session temp dir; the previous one is deleted first (nothing is kept across re-uploads)."""
    old = st.session_state.get("work_dir")
    if old is not None:
        shutil.rmtree(old, ignore_errors=True)
    work = Path(tempfile.mkdtemp(prefix="mbxai_app_"))
    st.session_state["work_dir"] = work
    return work


def output_space(model: str) -> str:
    """The SHAP output space of a model name: probability for RF, log-odds for the L1-logistic."""
    return "probability" if model == "rf" else "log-odds"


def warn_if_big(cohorts: list[Cohort]) -> None:
    """Warn when the loaded data is large enough that runs may take minutes."""
    n = sum(c.n for c in cohorts)
    if n > 2000:
        st.warning(f"{n} samples across {len(cohorts)} cohorts — runs may take several minutes.")


def _cohorts_for(key: str) -> list[Cohort]:
    cohorts = _COHORT_STORE.get(key)
    if cohorts is None:
        raise RuntimeError("cohorts are no longer in memory for this data key; load the data again on the Data page")
    return cohorts


@st.cache_data(show_spinner=False)
def run_validation_cached(key: str, model: str, n_splits: int, n_repeats: int, min_prevalence: float) -> dict:
    """service.run_validation, cached on data fingerprint + parameters."""
    return service.run_validation(_cohorts_for(key), model, n_splits=n_splits, n_repeats=n_repeats,
                                  min_prevalence=min_prevalence, transform=_TRANSFORM, n_jobs=-1)


@st.cache_data(show_spinner=False)
def run_global_cached(key: str, model: str, top_k: int) -> dict:
    """service.run_global_explanation, cached on data fingerprint + parameters.

    `top_k` is a service keyword argument, so it is passed among the model keywords.
    """
    return service.run_global_explanation(_cohorts_for(key), model, top_k=top_k, min_prevalence=_MIN_PREVALENCE,
                                          transform=_TRANSFORM, n_jobs=-1)


@st.cache_data(show_spinner=False)
def run_local_cached(key: str, model: str, scheme: str, n_splits: int, seed: int, k: int, top_n: int,
                     n_boot: int, correct_only: bool, n_estimators: int | None,
                     explainer: str = "path_dependent", per_cohort: bool = False) -> dict:
    """service.run_local, cached on data fingerprint + parameters.

    n_estimators=None omits the kwarg so make_model's default (500) applies; the app default is 300.
    per_cohort=True additionally recomputes PCA and clustering within each cohort (see run_local),
    under a separate cache key.
    """
    model_kw: dict = {"min_prevalence": _MIN_PREVALENCE, "transform": _TRANSFORM, "n_jobs": -1}
    if n_estimators is not None:
        model_kw["n_estimators"] = n_estimators
    return service.run_local(_cohorts_for(key), model, scheme=scheme, n_splits=n_splits, seed=seed, k=k,
                             top_n=top_n, n_boot=n_boot, correct_only=correct_only, explainer=explainer,
                             per_cohort=per_cohort, **model_kw)


@st.cache_data(show_spinner=False)
def recluster_cached(key: str, model: str, scheme: str, n_splits: int, seed: int, correct_only: bool, k: int,
                     top_n: int, n_estimators: int | None, run_k: int, explainer: str = "path_dependent",
                     per_cohort: bool = False) -> dict:
    """Re-run only the clustering steps for a different k, reusing the cached local run for everything else.

    The run_local_cached arguments must match the Local page's exactly so the cache is hit; `run_k` is
    the run's ORIGINAL k, because passing the page's k here would change the cache key and recompute the
    whole run (held-out SHAP included). Pooled mode returns the re-clustered result for the pooled SHAP
    PCA; per_cohort=True returns {cohort: {clusters, cluster_summary, cluster_stability}} re-clustered
    within each cohort.
    """
    local = run_local_cached(key, model, scheme, n_splits=n_splits, seed=seed, k=run_k, top_n=top_n,
                             n_boot=50, correct_only=correct_only, n_estimators=n_estimators,
                             explainer=explainer, per_cohort=per_cohort)
    if per_cohort:
        return {name: _recluster_one(local["result"], run["shap_pca"].scores, run["case_mask"], k=k,
                                     top_n=top_n, seed=seed)
                for name, run in local["per_cohort_runs"].items()}
    return _recluster_one(local["result"], local["shap_pca"].scores, local["case_mask"], k=k, top_n=top_n,
                          seed=seed)


def _recluster_one(result: LocalResult, scores: pd.DataFrame, case_mask: pd.Series, k: int, top_n: int,
                   seed: int) -> dict:
    """The clustering steps for one SHAP-PCA score matrix: labels, per-cluster summary, bootstrap stability."""
    clusters = cluster_cases(scores, case_mask, k=k, seed=seed)
    return {"clusters": clusters, "cluster_summary": describe_clusters(result, clusters, top_n=top_n),
            "cluster_stability": cluster_stability(scores, case_mask, k=k, n_boot=50, seed=seed)}
