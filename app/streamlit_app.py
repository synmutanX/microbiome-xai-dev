"""mbxai web app entry: the shared frame (sidebar + guided navigation) around the pages.

The entry is UI chrome only — it defines the page order with st.navigation (titles and icons in
app/nav.py), the sidebar (brand, research-use disclaimer, progress through the guided flow), and
runs the selected page. Every statistic comes from mbxai.service / mbxai.local / mbxai.report;
nothing is fitted here.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import common  # noqa: E402
import nav  # noqa: E402

st.set_page_config(page_title="mbxai — held-out microbiome explanations", page_icon=":microscope:",
                   layout="wide")

with st.sidebar:
    st.markdown("### :microscope: mbxai")
    st.markdown("> **Research use only — not a diagnostic.** SHAP explains the model, not the biology.")
    st.divider()
    # Progress through the guided flow: which steps are done (data loaded / run finished).
    key = common.fingerprint()
    data_done = key is not None and st.session_state.get("cohorts") is not None
    run_done = data_done and any(
        st.session_state.get(name, {}).get("key") == key for name in ("last_local", "validation", "global"))
    st.markdown(f"{'✅' if data_done else '⬜'} **1 · Data loaded**")
    st.markdown(f"{'✅' if run_done else '⬜'} **2 · Run finished**")
    cohorts = common.get_cohorts()
    source = st.session_state.get("data_source")
    if cohorts and source:
        st.caption(f"Data: {source['label']} — {len(cohorts)} cohorts, {sum(c.n for c in cohorts)} samples")
    else:
        st.caption("Start on **Home** and follow the pages in order.")

pg = st.navigation(nav.pages())
pg.run()
