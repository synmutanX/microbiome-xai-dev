"""Tests for the Streamlit web app (streamlit.testing.v1.AppTest).

The demo flow runs the real pipeline on simulated data with a small forest
(n_estimators=50) so this file stays well under a minute; page rendering must
be exception-free both with and without data.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

APP_DIR = Path(__file__).resolve().parents[1] / "app"
MAIN = APP_DIR / "streamlit_app.py"
PAGE_FILES = sorted((APP_DIR / "pages").glob("*.py"))

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import common  # noqa: E402

from mbxai import service  # noqa: E402


def _start() -> AppTest:
    """A fresh AppTest session on the entry page; the entry must render cleanly."""
    at = AppTest.from_file(str(MAIN), default_timeout=600)
    at.run()
    assert not at.exception, at.exception
    return at


def _load_demo(at: AppTest) -> None:
    """Load the offline demo data through the UI, as a user would."""
    at.switch_page("pages/2_Data.py").run()
    assert not at.exception, at.exception
    at.button(key="load_demo").click().run()
    assert not at.exception, at.exception
    assert at.session_state["cohorts"] is not None
    assert len(at.session_state["cohorts"]) == 3


def test_app_starts() -> None:
    assert _start()


def test_demo_flow_local() -> None:
    """Data page (demo) -> Local explanation page produces a held-out waterfall."""
    at = _start()
    _load_demo(at)
    at.switch_page("pages/5_Local_explanation.py").run()
    assert not at.exception, at.exception
    at.number_input(key="loc_n_estimators").set_value(50)
    at.button(key="loc_run").click().run()
    assert not at.exception, at.exception
    assert at.session_state["last_local"]["key"] == at.session_state["data_key"]
    assert at.session_state["last_local"]["params"]["n_estimators"] == 50
    assert at.selectbox(key="loc_subject").options          # subjects to pick from
    assert len(at.metric) >= 4                              # probability / label / fold / cohort


def test_all_pages_render() -> None:
    """After the demo load, every page renders without a run (placeholders instead)."""
    at = _start()
    _load_demo(at)
    assert PAGE_FILES, "the pages directory must not be empty"
    for path in PAGE_FILES:
        at.switch_page(f"pages/{path.name}").run()
        assert not at.exception, (path.name, at.exception)


def _run_small_local(at: AppTest) -> None:
    """Load the demo data and run a small held-out explanation (n_estimators=50) through the UI."""
    _load_demo(at)
    at.switch_page("pages/5_Local_explanation.py").run()
    assert not at.exception, at.exception
    at.number_input(key="loc_n_estimators").set_value(50)
    at.button(key="loc_run").click().run()
    assert not at.exception, at.exception


def test_pca_page_diagnostics() -> None:
    """After a small local run the PCA page renders the transfer diagnostics and the per-cohort toggle."""
    at = _start()
    _run_small_local(at)
    at.switch_page("pages/6_SHAP_PCA_subgroups.py").run()
    assert not at.exception, at.exception
    assert at.toggle(key="pca_per_cohort").value is False    # the per-cohort toggle exists, off by default
    assert len(at.dataframe) >= 2                           # fold + cohort diagnostics tables


def test_pca_page_per_cohort_mode() -> None:
    """Per-cohort mode recomputes the run and renders one tab per cohort."""
    at = _start()
    _run_small_local(at)
    at.switch_page("pages/6_SHAP_PCA_subgroups.py").run()
    at.toggle(key="pca_per_cohort").set_value(True).run()
    assert not at.exception, at.exception
    assert len(at.tabs) == 3                                # one tab per demo cohort
    assert len(at.dataframe) >= 5                           # diagnostics + 3 per-cohort cluster summaries


@pytest.fixture(scope="module")
def small_local(sim) -> dict:
    """A real, small service.run_local result on the conftest sim data, reused across the warning tests."""
    data_root, _ = sim
    config = {"seed": 42, "cohorts": [{"name": name, "type": "mlrepo", "directory": f"cohort_{name}",
                                       "task": "task-case-control.txt", "case_values": ["Case"],
                                       "control_values": ["Control"]} for name in ("A", "B", "C")]}
    cohorts = service.load_cohorts_from_config(config, data_root)
    return service.run_local(cohorts, "rf", scheme="lodo", n_splits=5, seed=42, k=2, top_n=10, n_boot=2,
                             correct_only=True, n_estimators=50)


def test_pca_page_transfer_warning(monkeypatch, small_local) -> None:
    """A run flagged as non-transferring and cohort-confounded shows both warnings on the PCA page."""
    local = dict(small_local)
    local["transfer"] = {"pooled_auc": 0.5, "min_fold_auc": 0.5, "threshold": 0.65, "warn": True,
                         "message": "held-out AUROC 0.50 ... not interpretable"}
    conf = dict(small_local["cluster_confounding"])
    conf.update({"cramers_v": 1.0, "confounded": True, "reason": "cluster 1 is 100% cohort A"})
    local["cluster_confounding"] = conf
    monkeypatch.setattr(common, "run_local_cached", lambda key, **kwargs: local)
    at = _start()
    _load_demo(at)
    params = {"model": "rf", "scheme": "auto", "n_splits": 5, "seed": 42, "k": 4, "top_n": 10, "n_boot": 50,
              "correct_only": True, "n_estimators": 50, "explainer": "path_dependent"}
    at.session_state["last_local"] = {"key": at.session_state["data_key"], "params": params}
    at.switch_page("pages/6_SHAP_PCA_subgroups.py").run()
    assert not at.exception, at.exception
    assert at.warning, "transfer / confounding warnings must show"
    assert any("held-out AUROC 0.50" in w.value for w in at.warning)
    assert any("strongly associated with cohort" in w.value for w in at.warning)
