"""mbxai web app: held-out local microbiome explanations (Streamlit multipage entry point).

Pages live in app/pages/ and are auto-discovered in filename order. The app is UI only — every
statistic comes from mbxai.service / mbxai.local / mbxai.report; nothing is fitted here.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import common  # noqa: E402

st.set_page_config(page_title="mbxai — held-out microbiome explanations", page_icon=":microscope:",
                   layout="wide")

with st.sidebar:
    st.markdown("### mbxai")
    st.markdown("> **Research use only — not a diagnostic.** SHAP explains the model, not the biology.")
    st.caption("Start on **Data**, then try **Local explanation**.")
    cohorts = common.get_cohorts()
    source = st.session_state.get("data_source")
    if cohorts and source:
        st.markdown(f"**Data:** {source['label']}")
        st.caption(f"{len(cohorts)} cohorts · {sum(c.n for c in cohorts)} samples · key `{source['key'][:18]}`")
    else:
        st.info("No data loaded — open the **Data** page.")

st.title("mbxai: held-out microbiome explanations")
st.markdown(
    "Which taxa drive a microbiome classifier, and why did it call *this* subject a case? Every subject is "
    "explained by a model that did not see it. See the **About** page for the idea and the citations."
)
if cohorts is None:
    st.info("No data loaded yet — head to **Data** (first page in the sidebar) and load the offline demo.")
