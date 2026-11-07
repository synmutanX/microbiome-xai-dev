"""About page: what the app computes, global vs local explanation, and the citations."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

st.title("About this app")

st.warning("**Research use only — not a diagnostic. SHAP explains the model, not the biology.**")

st.markdown(
    """
    This app trains a case/control classifier on microbiome abundance tables and explains what it learned.
    The **global** explanation shows which taxa matter on average across subjects: out-of-fold SHAP
    importance, prevalence, and whether abundance is higher in cases or controls.
    The **local** explanation answers a different question: why did the model call *this* subject a case?
    Every subject is explained by a model that did not see it (held-out SHAP), so explanations stay honest
    even for samples the classifier was evaluated on.
    """
)

st.subheader("Citations")
st.markdown(
    "- Rynazal et al. 2023, *Genome Biology* 24:21, doi:10.1186/s13059-023-02858-4"
    " (the SHAPMAT-style local-explanation analysis this app builds on).\n"
    "- Lundberg, S. M. & Lee, S.-I. (2017). \"A Unified Approach to Interpreting Model Predictions\","
    " NeurIPS 2017 (SHAP)."
)

st.caption("All numbers come from leakage-free pipelines: filtering and transforms are fitted inside each fold.")
