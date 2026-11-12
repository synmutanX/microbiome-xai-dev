"""Plain-language summaries of the app's results (SPEC_UI M10.5).

Pure functions: numbers in, text out — no Streamlit, so they are unit-testable without an app.
Wording always describes the MODEL ("the model relied on", "pushed this prediction up"), never
causation or a clinical claim. The AUROC wording bands are defined here, in one place, and reused
by every page that shows an AUROC.
"""

from __future__ import annotations

import style

# (threshold, wording band): the first band whose threshold the AUROC meets. One place only.
AUROC_BANDS: tuple[tuple[float, str], ...] = ((0.80, "strong"), (0.65, "moderate"), (0.0, "weak"))

# Band -> how the model separates cases from controls, in plain words.
_BAND_PHRASES = {
    "strong": "separates cases from controls well",
    "moderate": "separates cases from controls moderately well",
    "weak": "struggles to separate cases from controls",
}


def auroc_band(auc: float) -> str:
    """The wording band of an AUROC: strong (>= 0.80), moderate (0.65-0.80), weak (< 0.65)."""
    for threshold, band in AUROC_BANDS:
        if auc >= threshold:
            return band
    return "weak"


def _join_names(names: list[str]) -> str:
    """'A, B and C' for a short taxon list; 'none of the shown taxa' when empty."""
    if not names:
        return "none of the shown taxa"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def validation_summary(cohort: str, auc: float, ci_low: float, ci_high: float) -> str:
    """Plain-language sentence for one cohort's held-out AUROC, with its 95% CI."""
    return (f"**{cohort}:** held-out AUROC {style.fmt_dec2(auc)} (95% CI {style.fmt_dec2(ci_low)}–"
            f"{style.fmt_dec2(ci_high)}) — the model {_BAND_PHRASES[auroc_band(auc)]} in this cohort.")


def transfer_summary(pooled_auc: float, min_fold_auc: float, warns: bool) -> str:
    """Plain-language verdict for the M7 transfer check (pooled + weakest held-out fold AUROC)."""
    if warns:
        return (f"**The model does not transfer reliably:** pooled held-out AUROC {style.fmt_dec2(pooled_auc)}, "
                f"weakest fold {style.fmt_dec2(min_fold_auc)} (below 0.65). Subgroups from such a model can "
                f"separate cohorts instead of disease subgroups — interpret them with care.")
    return (f"**The model transfers across cohorts:** pooled held-out AUROC {style.fmt_dec2(pooled_auc)}, "
            f"weakest fold {style.fmt_dec2(min_fold_auc)}.")


def confounding_summary(cramers_v: float) -> str:
    """Plain-language rephrase of the M7 cluster-vs-cohort confounding warning."""
    return (f"**The case subgroups line up with cohorts, not with the disease** (Cramér's V "
            f"{style.fmt_dec2(cramers_v)}): what looks like disease subgroups may really be cohort "
            f"differences. Per-cohort mode re-runs the analysis within each cohort.")


def global_summary(cohort: str, top_taxa: list[str]) -> str:
    """Plain-language sentence for one cohort's global (mean |SHAP|) importance table."""
    return (f"**{cohort}:** on average across subjects, the model relied most on {_join_names(top_taxa)}.")


def local_summary(subject: str, prob: float, case_label: str, up_taxa: list[str],
                  down_taxa: list[str]) -> str:
    """Plain-language sentence for one subject's held-out prediction and its biggest SHAP pushes."""
    return (f"The model gave subject **{subject}** a **{style.fmt_pct(prob)}** probability of "
            f"{case_label}. The taxa that pushed this prediction up most were {_join_names(up_taxa)}; "
            f"the taxa that pushed it down most were {_join_names(down_taxa)}.")
