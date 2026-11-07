# Progress log

One short entry per milestone: what was done, commit hash, quality-gate status.

- [M0] Baseline: created branch `feat/webapp` from `main`; re-verified the editable install with dev extra
  (uv — the project venv ships without `pip`, no new packages); quality gate green on untouched `main`
  (ruff clean, 15 tests passed in ~49 s, public-safety scan of 44 files clean). Read `src/mbxai/*.py`,
  `scripts/reproduce_rynazal2023.py`, notebooks 06–09 and `tests/test_mbxai.py`; created this file,
  `DECISIONS.md` and `MORNING_REPORT.md`. Commit: efa36af
- [M1] `src/mbxai/local.py` (shap_with_base, held_out_shap lodo/oof, LocalResult, shap_pca/abundance_pca,
  elbow_silhouette, cluster_cases, cluster_stability, describe_clusters, waterfall_frame) + 19 tests in
  `tests/test_local.py`; `sim` fixture moved verbatim to `tests/conftest.py`. Gate green: ruff clean,
  34 tests passed in 48 s (test_local runs in 2.4 s), public safety clean. Commit: 85b67b9

- [M2] `src/mbxai/service.py` (load_cohorts_from_config / load_cohorts_from_upload with CSV support + cohort
  split, download_mlrepo, run_validation, run_global_explanation, run_local with auto scheme and
  additivity guardrail); `mbxai local` subcommand writing 9 outputs; `report.plot_pca_pair` +
  `report.plot_waterfall`; 11 tests in `tests/test_service.py`. Gate green (ruff, 45 tests in 78 s,
  safety) and acceptance smoke: `mbxai local configs/simulated.yaml --out results/local_sim` → all files,
  lodo, probability space, additivity_max_abs_error 0.0. Commit: (hash appended after commit)
