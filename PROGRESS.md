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
  configs/simulated.yaml`, streamlit server health ok. Commit: (hash after commit)
