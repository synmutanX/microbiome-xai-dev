# Decisions

Ambiguities resolved overnight, one line each: `- [M#] decision | alternatives considered | why`.

- [M0] Re-verified the editable install with `uv pip install -e ".[dev]"` (same result as `pip install -e`;
  no new packages) | `python -m ensurepip` then real pip; skipping the step | the project venv has no `pip`
  module; uv was already on PATH and the spec only needs the dev extra importable and up to date.
- [M1] `shap_with_base` keeps the explainer setup of `mbxai.explain.shap_for_model` (path-dependent TreeExplainer
  for RF, LinearExplainer on the training background for the L1-logistic) | interventional TreeExplainer with the
  test set as background, exactly as `reproduce_rynazal2023.py` | consistency with the library's existing
  convention; additivity verified exact in both spaces (RF: probability, max err ~1e-16 on a probe; logistic:
  log-odds, ~1e-15), so the paper's guarantee still holds.
- [M1] `held_out_shap(**model_kw)` accepts both `make_model` kwargs (`min_prevalence`, `transform`, `n_jobs`)
  and classifier hyper-parameters such as `n_estimators` (applied via `Pipeline.set_params("clf__…")`) | change
  `make_model` to take `n_estimators`; app-only wrapper model factory | `make_model` is public and its signature
  must not change; `set_params` achieves the same without touching existing behaviour.
- [M2] `mbxai local --scheme` defaults to `auto`: LODO when the config has ≥ 2 cohorts, OOF for a single cohort
  | hard default `lodo` (SPEC literal) | SPEC M4 requires `mbxai local configs/cirrhosis_china.yaml` (one cohort)
  to work without extra flags; `lodo`/`oof` remain explicit choices.
- [M2] Uploaded CSV/CSV.gz tables are converted once into temp TSVs for `load_table` (textually lossless,
  dtype=str) | editing `load_table` to accept a separator argument | `load_table` is an existing public
  function whose signature/behaviour must not change.
- [M2] `mbxai local --scheme` default `auto`, `download_mlrepo` moved into service.py with `cmd_fetch`
  keeping its clean `sys.exit` one-line error | propagating the ValueError to the CLI surface | M4 needs
  single-cohort configs to work unflagged; the CLI UX stays identical to `main`.
- [M2] `n_estimators` (and any non-make_model kwarg) only reaches local-explanation runs via
  `held_out_shap`'s `set_params` hook; `run_validation` / `run_global_explanation` forward only
  make_model kwargs (min_prevalence, transform, n_jobs) | changing `make_model` or `within_cohort_cv`
  to accept classifier hyper-parameters | public signatures must not change; the app's tree-count
  control targets the expensive SHAP runs, and SPEC's validation page exposes only model/repeats/prevalence.
- [M3] Cached app runners are keyed on a data-only fingerprint (hash of X, y and sample ids) + parameters,
  with cohorts kept in a module-level store | letting st.cache_data hash Cohort objects directly | streamlit
  cannot reliably hash custom dataclasses; the SPEC asks for "keyed on data hash + parameters".
- [M3] App default RF n_estimators = 300 (widget range 50–1000); CLI default stays 500 | 500 in the app too |
  SPEC asks for 300 in the app with the CLI default unchanged; lower values keep the demo fast.
- [M3] `use_container_width=True` retained although streamlit 1.67 deprecates it | switching to
  `width="stretch"` | the declared floor is streamlit>=1.40, which predates the new argument; revisit on the
  next streamlit bump (noted for the morning report).
- [M3] Uploads and demo data live in a per-session temp work dir that is deleted and recreated on every
  (re-)load; MLRepo downloads go to ~/.cache/mbxai (outside the repo) | writing into the repo tree |
  SPEC: nothing is written into the repo; cache dir outside the repo.
- [M4] The IBD config ships with `<STUDY_NAME_FROM_studies.tsv>` placeholders (3 cohorts) and a commented-out
  UC / Crohn's variant subsetting on the `disease` metadata column | inventing plausible study names, running
  the export | no R/Bioconductor on this machine and AGENTS forbids invented study names; the config header
  tells the user to fill the names from studies.tsv (listed under "Sofyan must verify").
- [M4] `mbxai local --scheme auto` resolves single-cohort configs to oof, so the cirrhosis config runs
  unmodified (SPEC M4 requires exactly that); T2D (2 cohorts) runs lodo. Both verified on downloaded MLRepo
  data with additivity_max_abs_error 0.0.
- [M5] Local image verification via Apptainer (pull → sandbox → `fakeroot` RUN steps →
  `apptainer build --fakeroot`) instead of `docker build` | skipping the local build entirely |
  docker is not installed; the SPEC waives the local build but the apptainer mirror (per the
  apptainer-build-without-docker recipe) proves the Dockerfile steps end to end, including an in-image
  `streamlit run` whose health endpoint answers. Note: the sandbox needed `mkdir -p /repo` before the
  bind (no overlay) and the final SIF needed `--fakeroot` (subuid-owned chown files are unreadable
  otherwise); the SIF stays in /tmp, nothing large enters the repo.
