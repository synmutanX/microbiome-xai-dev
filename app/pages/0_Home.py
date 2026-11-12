"""Home page: what the app is for, the 3-step guided flow, and one-click example/demo loaders."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import common  # noqa: E402
import nav  # noqa: E402

st.title("mbxai: held-out microbiome explanations")
st.markdown(
    "See which taxa drive a case/control microbiome classifier, and why the model called *this* "
    "subject a case — with explanations you can trust: every subject is explained by a model that "
    "did not see it."
)

st.subheader("How it works")
steps = [
    (":material/upload_file:", "**1 · Load data**", "Pick a public dataset, try the offline demo, or upload your own tables."),
    (":material/checklist:", "**2 · Run**", "One click fits leakage-free models and computes held-out SHAP values."),
    (":material/insights:", "**3 · Explore**", "Read plain-language summaries, charts, and per-subject waterfalls."),
]
cols = st.columns(3)
for col, (icon, title, desc) in zip(cols, steps):
    with col:
        st.markdown(f"{icon} {title}")
        st.caption(desc)

st.divider()
left, right = st.columns([2, 1])
with left:
    st.markdown("**New here?** Load a real public dataset and look around — no setup needed.")
    if st.button("Try an example (cirrhosis, ~4 MB)", type="primary", use_container_width=True, key="home_example"):
        if common.load_public_example(["qin2014"], common.ROOT / "configs" / "cirrhosis_china.yaml"):
            st.switch_page("pages/2_Data.py")
    st.caption("Downloads the public cirrhosis shotgun dataset (MLRepo, Vangay et al. 2019) once into "
               "~/.cache/mbxai and continues to the Data page.")
with right:
    with st.expander("No network? Use the offline demo"):
        if st.button("Load demo data (simulated)", key="home_demo"):
            common.load_demo()
            st.switch_page("pages/2_Data.py")
        st.caption("Three simulated cohorts with a shared signal and a drug confounder — works offline.")

st.divider()
cohorts = common.get_cohorts()
if cohorts:
    source = st.session_state.get("data_source") or {}
    st.success(f"Data already loaded ({source.get('label')}) — continue the guided flow.")
nav.next_step_button(Path(__file__).name)
