"""Glossary page: one-line definitions of the terms the app uses, and why each matters here."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

# (term, one-line definition, why it matters in this app). Plain sentences; model wording only.
TERMS: list[tuple[str, str, str]] = [
    ("SHAP value",
     "How much one taxon moved one subject's prediction away from the base value, in the model's "
     "output units (probability for the random forest, log-odds for the L1-logistic).",
     "Every waterfall and importance chart in this app is built from held-out SHAP values."),
    ("Base value",
     "The model's average prediction over its training data — the starting point a waterfall returns to.",
     "Each subject's prediction equals the base value plus that subject's SHAP values."),
    ("Local vs global explanation",
     "Local explains one subject's prediction; global summarises all subjects at once (mean |SHAP| per taxon).",
     "Use the Local page for 'why this subject', the Global page for 'which taxa matter overall'."),
    ("Held-out / out-of-fold",
     "A prediction or SHAP value computed by a model that never saw that sample during training.",
     "Every number in this app is held-out, so explanations stay honest even for evaluated samples."),
    ("LODO",
     "Leave-one-dataset-out: train on all cohorts but one, then test on the left-out cohort.",
     "It shows whether a model trained elsewhere works in a new cohort — the app picks it automatically "
     "when there are two or more cohorts."),
    ("AUROC",
     "The probability that the model ranks a random case above a random control; 0.5 is chance, 1 is perfect.",
     "It is the main accuracy number reported per cohort and per fold."),
    ("Confidence interval (CI)",
     "A range that would contain the true value in about 95% of repeated studies.",
     "A wide CI around an AUROC means the accuracy estimate itself is uncertain."),
    ("PCA",
     "A projection of many correlated features onto two axes that keeps as much variation as possible.",
     "The subgroup maps place every subject on the first two principal components (PC1, PC2)."),
    ("Loading",
     "How strongly a taxon pulls samples along a PCA axis; drawn as an arrow on the maps.",
     "Long arrows are the taxa that spread the map most — hover a marker for exact values."),
    ("k-means",
     "A method that splits points into k groups so that each point sits close to its group's centre.",
     "Case subjects are grouped into k subgroups on the SHAP-PCA map; k is adjustable."),
    ("Silhouette",
     "A score for how well each point fits its cluster: 1 = tight, 0 = on the border, negative = misplaced.",
     "Reported for every candidate k to help choose the number of subgroups."),
    ("ARI",
     "Adjusted Rand Index: agreement between two clusterings, corrected for chance (0 = chance, 1 = identical).",
     "Bootstrap re-clusterings are compared with ARI to measure subgroup stability."),
    ("Cramér's V",
     "The strength of association between two categorical variables, from 0 (none) to 1 (perfect).",
     "Used to detect subgroups that only track the cohort a subject came from (confounding)."),
    ("Prevalence filter",
     "Dropping taxa that appear in fewer than a set fraction of samples.",
     "Rare taxa add noise; the filter is fitted inside each training fold so it cannot leak."),
    ("Relative abundance",
     "Each sample's taxon counts expressed as a fraction of that sample's total.",
     "The input format of every abundance table; the app log-transforms it before modelling."),
]

st.title("Glossary")
st.caption("One-line definitions of the terms this app uses, and why each one matters here. "
           "Charts link back to this page from their 'How to read this chart' expander.")

for term, definition, why in TERMS:
    st.markdown(f"**{term}** — {definition}")
    st.caption(f"Why it matters here: {why}")
    st.divider()

import nav  # noqa: E402

nav.next_step_button(Path(__file__).name)
