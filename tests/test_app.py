"""Tests for the Streamlit web app (streamlit.testing.v1.AppTest).

The demo flow runs the real pipeline on simulated data with a small forest
(n_estimators=50) so this file stays well under a minute; page rendering must
be exception-free both with and without data.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

APP_DIR = Path(__file__).resolve().parents[1] / "app"
MAIN = APP_DIR / "streamlit_app.py"
PAGE_FILES = sorted((APP_DIR / "pages").glob("*.py"))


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
