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
  lodo, probability space, additivity_max_abs_error 0.0. Commit: 7baf63a

- [M3] Streamlit app: `app/streamlit_app.py` + 7 pages (`app/pages/`) + `app/common.py` (fingerprint-keyed
  `st.cache_data` runners, session-state contract); Data page with offline demo / MLRepo download into
  ~/.cache/mbxai / curatedMetagenomicData loader / upload flow with per-session temp dir; Validation,
  Global explanation, Local explanation (plotly waterfall, subject filters, side-by-side), SHAP-PCA &
  subgroups (colour-by, loadings, elbow, re-cluster, ARI), Download (zip + reproducible config.yaml);
  pyproject gains the `app` extra (streamlit, plotly). Gate green: ruff incl. app, 48 tests in 80 s
  (test_app 3 s), safety 65 files; headless `streamlit run` server started, `/_stcore/health` ok, and
  AppTest verifies start + demo flow + all pages. Commit: 3038a57

- [M4] `scripts/export_curatedMetagenomicData.R` takes an optional second argument for the case condition
  (default CRC — current command and output unchanged); `configs/ibd_curatedMetagenomicData.yaml` with
  `<STUDY_NAME_FROM_studies.tsv>` placeholders and a commented UC/Crohn's variant. Verified on real data:
  `mbxai local configs/cirrhosis_china.yaml --out results/local_cirrhosis` (single cohort → scheme oof,
  130 samples, additivity 0.0, top cluster taxa are the known oral-bacteria signature) and
  `mbxai local configs/t2d_sweden_china.yaml --out results/local_t2d` (lodo, 220 samples, additivity 0.0).
  R itself unavailable on this machine — script reviewed line by line only. Gate green (ruff, 48 tests in
  81 s, safety 65 files). Commit: 3339af3

- [M5] `Dockerfile` (python:3.12-slim, `pip install ".[app]"`, non-root user, EXPOSE 8501, urllib healthcheck
  on /_stcore/health, `streamlit run app/streamlit_app.py --server.address=0.0.0.0`), `.dockerignore`
  (allowlist: pyproject/README/LICENSE/src/app/configs), `.github/workflows/ci.yml`: checks job installs
  `.[dev,app]` and lints `app`, new build-only `docker` job (no push, no login), `real-data` untouched.
  Docker absent on this machine: image assembled with Apptainer (pull python:3.12-slim → sandbox →
  fakeroot RUN steps → `apptainer build --fakeroot mbxai-app.sif sandbox/`, 277 MB) — the in-image
  `streamlit run` served `/_stcore/health` = ok and `import mbxai` works; the SIF lives in /tmp (never
  committed). Gate green (ruff incl. app, 48 tests in 81 s, safety 65 files). Commit: b03297b

- [M6] README gains a "Web app" section (run locally, run with Docker, screenshot placeholder
  docs/images/webapp_local.png for Sofyan to add, the future-work link to Rynazal et al. 2023, the
  AI-assisted-coding authorship note, the research-use disclaimer); MORNING_REPORT.md finished.
  Final gate green on the full acceptance sequence: `uv pip install -e ".[dev,app]"`, ruff
  (src/tests/scripts/app), pytest 48 passed, public safety, `mbxai simulate && mbxai local
  configs/simulated.yaml`, streamlit server health ok. Commit: 5591f0d

- [M7] Transfer safeguards: `fold_metrics` / `cohort_metrics` (AUROC + fraction predicted as case, per fold
  and per cohort) in local_summary.json, `tables/fold_metrics.tsv`+`cohort_metrics.tsv` and the app's new
  "Model transfer diagnostics" section; warnings in CLI and on the SHAP-PCA page when held-out AUROC < 0.65
  (pooled or any fold) or clusters are confounded with cohort (Cramér's V > 0.5 / any cluster > 90% one
  cohort) with the cluster x cohort crosstab shown; per-cohort SHAP-PCA + clustering mode (CLI
  `--per-cohort`, app toggle, per-cohort tables/figures/zip); explainer option `--explainer
  path_dependent|interventional` (paper's setting, additivity held, ~1e-8). 19 new tests (local 46-file,
  service e2e --per-cohort, app diagnostics/per-cohort/monkeypatched warnings). Gate green: ruff clean,
  67 tests in 92 s, safety 65 files. Verified on real data: T2D LODO prints both warnings (AUROC 0.49 /
  min fold 0.48; Cramér's V 1.00, cluster 1 = 100% China) + crosstab; cirrhosis stays warning-free;
  per-cohort and interventional runs on cirrhosis/simulated produce all files with additivity 0.0.
  Commit: 08a57cf

- [M8] Paper-validation script `scripts/compare_with_rynazal2023.py`: loads curatedCRC.csv via the
  reference module's own loader (importlib, file untouched), builds one Cohort per study, runs
  `run_local` (lodo, rf, interventional, seed 0) and the paper pipeline per study; reports per-study
  AUROC both sides, mean-|SHAP| Spearman, PC1/PC2 sign-invariant Spearman + Procrustes disparity,
  k=4 ARI and the M7 warnings into `results/compare_rynazal2023/` (7 files incl. an
  expected-differences markdown). The real CSV is ABSENT on this machine — validated mechanically on a
  synthetic stand-in in /tmp (deterministic, all outputs, missing-data path exits 2 with instructions);
  blocked entry written in MORNING_REPORT.md. App: the demo data's confounding warning now explains it
  is intentional, with a one-click "Switch to per-cohort mode" button (AppTest-verified: click flips
  the toggle and renders 3 per-cohort tabs). Gate green: ruff clean, 67 tests in 107 s, safety 66
  files. Commit: 119b797

- [M9] Browser-test fixes: SHAP-PCA page now gives the abundance and SHAP panels their own axis ranges
  and scales loading arrows per panel (arrows anchored at the data origin, labels pushed 15% past the
  tip, one hoverable x-marker per loading) — the shared range previously collapsed all SHAP points into
  one dot; `waterfall_frame` counts only the subject's non-zero SHAP taxa in "other N taxa" (fold-filter
  taxa have SHAP exactly 0) with additivity kept; "Taxa shown" control (5–30, default 10) on the Local
  page, display-only (no re-run); `.streamlit/config.toml` (headless, gatherUsageStats=false) + README
  line + Docker COPY/.dockerignore entry — server log confirms the usage-statistics banner is gone.
  Tests: new axis-range test (SHAP panel range = SHAP score range, 100x different from abundance) +
  zero-count waterfall unit test; waterfall integration test updated. Gate green: ruff clean, 69 tests
  in 93 s, safety 67 files. Commit: baea7ea

- [M10] SPEC_UI run on feat/webapp-ui: st.navigation/st.Page guided order (Home → … → Glossary →
  About, titles+icons in app/nav.py), new Home page with the "Try an example (cirrhosis, ~4 MB)"
  one-click loader (shared common.load_demo/load_public_example), new Glossary page (15 terms),
  sidebar progress indicator + "Next step →" on every page, "How to read this chart" expanders
  (one place: common.HOW_TO_READ), plain-language summaries (app/summaries.py; AUROC bands in ONE
  place), app/style.py Okabe-Ito case/control pair + marker shapes used on every chart, theme
  primaryColor, metric cards + tables in expanders, deterministic collision-avoiding PCA loading
  labels (overflowing labels drop to hover-only), probabilities as % / 2-decimal scores. Gate green:
  ruff clean, 72 tests in 92 s, safety 74 files. Commit: f4e0862

- [M11] app/i18n.py (t() with str.format placeholders, en source + fallback, browser-locale default
  via st.context.locale, language selector in st.session_state["lang"]), app/locales/{en,ja,id}.yaml
  (289 identical keys; ja/id as en-copies pending M12), every user-visible app string through t()
  (entry, common, nav, summaries, all 9 pages), summaries take a lang kwarg, format_func display
  translation for semantic selectboxes, tests/test_i18n.py (locale consistency + placeholders,
  no-empty, static no-literals check with documented allow-list, t()-key existence, summaries per
  language + edges, AppTest demo flow per language with translated titles). Gate green: ruff clean,
  84 tests in 96 s, safety 79 files. Commit: a02963f

- [M12] Machine-drafted ja.yaml + id.yaml (both headed "Needs review by a native speaker";
  terminology per SPEC + GLOSSARY.md, placeholders/keys guarded by tests + scripts/verify_locale.py),
  app/locales/GLOSSARY.md generated from the three locale files, translated selectbox values with
  reverse maps (format_func broke AppTest state replay — see DECISIONS), Local-page column widths
  for the long ID checkbox label, pooled "other N taxa" row excluded from the plain-language local
  summary. Browser verification at 1280 px in EN/JA/ID (real click-through: Home → example → Local
  run → Subgroups; no horizontal overflow, no clipped labels). Gate green: ruff clean, 84 tests in
  95 s, safety 81 files. Commit: 0c48d87

- [M13] README web app section (language selector, guided flow, machine-drafted-translation note),
  MORNING_REPORT.md section for this run (status, how to try it per language, "Sofyan must verify",
  known issues, decisions), DECISIONS.md entries for M10–M12. Gate green: ruff clean, 84 tests,
  safety check. Commit: (this commit)
