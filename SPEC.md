# SPEC: mbxai web app (branch `feat/webapp`)

## 1. Goal

A no-code web interface that lets microbiome researchers explore **local-explanation (per-subject SHAP)**
analyses, as proposed in the future-work section of Rynazal et al. 2023 (*Genome Biology* 24:21,
doi:10.1186/s13059-023-02858-4):

1. a web application with the paper's functionality, usable without writing code, and
2. the same analysis applied to diseases other than colorectal cancer (CRC).

The app is built **on top of `mbxai`**, so it inherits what `mbxai` already does better than the original
pipeline: leakage-free pipelines (filtering and transforms fitted inside each fold), held-out SHAP,
bootstrap CIs on AUROC, transfer / leave-one-study-out validation and confounder checks.

## 2. Non-goals (do NOT build these tonight)

- deployment, authentication, user accounts, databases, background job queues
- running R / Bioconductor from the app
- new ML models, deep learning, functional (HUMAnN/KEGG) profiles
- changes to `scripts/reproduce_rynazal2023.py`, `scripts/plot_rynazal2023.py` or `notebooks/`

## 3. Architecture

```
src/mbxai/local.py      NEW  pure functions for local explanations (no Streamlit import)
src/mbxai/service.py    NEW  thin service layer: options in -> plain result objects out.
                             Used by the CLI and the app. A future Flask/FastAPI API will call this too.
src/mbxai/cli.py        EDIT add `mbxai local` subcommand
app/streamlit_app.py    NEW  entry point (multipage)
app/pages/*.py          NEW  UI only. No statistics or ML logic in app/: call mbxai.service.
tests/test_local.py     NEW
tests/test_app.py       NEW  (pytest.importorskip("streamlit"))
tests/conftest.py       NEW  move the `sim` fixture here if both test files need it (keep it identical)
Dockerfile, .dockerignore  NEW
```

Dependencies: add an optional extra in `pyproject.toml`, leave core dependencies unchanged.

```toml
[project.optional-dependencies]
app = ["streamlit>=1.40", "plotly>=5.20"]
```

## 4. Milestones (do them in order; commit after each)

### M0: Baseline
- Create branch `feat/webapp` from `main`.
- `pip install -e ".[dev]"`, then run the quality gate (see AGENTS.md). It must be green before you change anything.
  If it is not green on `main`, record the failure in MORNING_REPORT.md and continue anyway, without "fixing" existing tests.
- Read `src/mbxai/*.py`, `scripts/reproduce_rynazal2023.py`, `notebooks/06`–`09` and `tests/test_mbxai.py`.
- Create `PROGRESS.md`, `DECISIONS.md` and `MORNING_REPORT.md` (skeletons).

### M1: Library: `src/mbxai/local.py`
Port the paper's analysis from `scripts/reproduce_rynazal2023.py` / notebooks into tested library functions that
reuse `mbxai.models.make_model` and `mbxai.explain.shap_for_model`. **Do not change the signature or behaviour
of existing functions.** Add new helpers instead.

| Function | What it does |
|---|---|
| `shap_with_base(model, X_explain, X_background) -> (DataFrame, float, str)` | Like `shap_for_model` but also returns the explainer's expected value and the output space (`"probability"` for RF TreeSHAP, `"log-odds"` for the L1-logistic LinearExplainer). |
| `held_out_shap(cohorts, model_name, scheme="lodo"\|"oof", n_splits=5, seed=42, **model_kw) -> LocalResult` | Every sample is explained by a model that did NOT see it. `lodo`: leave-one-dataset-out across cohorts (needs ≥2 cohorts; features = union of taxa, missing filled with 0 via `align_features`). `oof`: stratified K-fold within each cohort (works for one cohort). |
| `LocalResult` (dataclass) | `shap` (samples × taxa, 0 for taxa a fold model did not use), `base_value` (Series per sample), `output` (Series: model output in `output_space`), `prob` (Series: predicted case probability), `y`, `fold` (Series: held-out cohort name or fold id), `cohort` (Series), `X` (relative abundance), `output_space`, `model_name`, `scheme`. |
| `correctly_predicted(result, threshold=0.5) -> Series[bool]` | As in the paper, PCA is run on correctly predicted subjects by default. |
| `shap_pca(shap_df, n_components=2, seed=0) -> PCAResult` | PCA on SHAP values, unscaled (as in the paper), all-zero columns dropped. Returns scores, loadings and explained variance ratio. |
| `abundance_pca(X, transform="log", seed=0) -> PCAResult` | Same, on log10(abundance + 1e-5), for the side-by-side comparison the paper makes (Fig. 3). |
| `elbow_silhouette(scores, ks=range(1, 9), seed=0) -> DataFrame` | Inertia for every k, silhouette for k ≥ 2. |
| `cluster_cases(scores, case_mask, k=4, seed=0) -> Series` | k-means on PC1/PC2 of **case subjects only**: k-means++, `n_init=10`, `max_iter=1000`, labels numbered 1..k (same settings as `reproduce_rynazal2023.py`). |
| `cluster_stability(scores, case_mask, k, n_boot=50, seed=0) -> dict` | Improvement over the paper: mean adjusted Rand index of bootstrap re-clusterings vs the full-data clustering. |
| `describe_clusters(result, clusters, top_n=10) -> DataFrame` | Per cluster: n, mean/median predicted probability, top taxa by mean SHAP within the cluster. Optionally a metadata column (e.g. `ajcc_stage`) cross-tab if present. |
| `waterfall_frame(result, sample_id, top_n=10) -> DataFrame` | Rows for the top_n taxa by \|SHAP\| plus one "other N taxa" row. Columns: taxon, abundance, shap, cumulative. Also base value and final output. Rows + base must equal the final output. |

Tests (`tests/test_local.py`, simulated data, small settings so the file runs in < 60 s):
- additivity: `base_value + shap.sum(axis=1) ≈ output` for **rf** (probability) and **lasso** (log-odds), atol 1e-4
- LODO correctness: for every sample, `fold == cohort` (the sample's own cohort was held out)
- `prob` from `held_out_shap` equals `predict_proba` of the same held-out fold model
- determinism: same seed → identical SHAP, PCA and cluster labels
- `cluster_cases` labels are exactly 1..k and only case subjects are labelled
- `waterfall_frame` rows + base equal the sample's output
- `oof` scheme works with a single cohort; `lodo` with one cohort raises a clear `ValueError`

### M2: Service layer + CLI
- `src/mbxai/service.py`: functions such as `load_cohorts_from_config(config, data_root)`,
  `load_cohorts_from_upload(abundance_path, metadata_path, sample_col, label_col, case_values, control_values, cohort_col=None)`
  (splits into cohorts by `cohort_col` if given), `run_validation(...)`, `run_global_explanation(...)`, `run_local(...)`.
  These return plain dataclasses / DataFrames; no plotting, no Streamlit.
- `mbxai local CONFIG --out DIR [--scheme lodo|oof] [--model rf|lasso] [--k 4] [--data-root .]` writes
  `tables/local_shap.tsv`, `tables/predictions.tsv` (sample, cohort, fold, y, prob, base_value, output),
  `tables/shap_pca.tsv`, `tables/abundance_pca.tsv`, `tables/clusters.tsv`, `tables/cluster_summary.tsv`,
  `figures/pca_shap_vs_abundance.png`, `figures/waterfall_example.png`, `local_summary.json`.
- End-to-end test: `simulate` → `mbxai local configs/simulated.yaml` into `tmp_path`, check all files exist.
- `mbxai run` output must be unchanged (existing tests stay untouched and green).

### M3: Streamlit app
Run with `streamlit run app/streamlit_app.py`. Pages:

1. **About**: what the app does, the "local vs global explanation" idea in 3–4 sentences, citations
   (Rynazal et al. 2023; SHAPMAT; Lundberg & Lee 2017), and a visible disclaimer: *research use only, not a
   diagnostic; SHAP explains the model, not the biology*.
2. **Data**: three sources:
   - *Demo (offline)*: generate simulated data with `mbxai.simulate` into a temp dir. Must work with no network.
   - *Public datasets*: MLRepo T2D (Sweden/China) and cirrhosis (button downloads ~4 MB with the existing
     fetch code into a cache dir outside the repo); CRC / IBD configs are listed with instructions to run the R export
     first and a field for the data directory.
   - *Upload*: abundance table (TSV/CSV; taxa × samples or samples × taxa toggle) + metadata table; pick sample column,
     label column, case values, control values, optional cohort/study column (enables LODO). Uploaded files go to a
     per-session temp dir that is deleted on re-upload; nothing is written into the repo.
   - Show the cohort summary table. Validate: ≥10 cases and ≥10 controls per cohort, otherwise a clear message.
3. **Validation**: model (rf / lasso), CV repeats (default 3 in the app), min prevalence. Within-cohort AUROC with
   95% CI; transfer matrix and LOSO when ≥2 cohorts.
4. **Global explanation**: importance table + bar chart (mean |SHAP|, direction, prevalence, top-k stability);
   if ≥2 cohorts, overlap/Jaccard between cohorts (reuse `compare_importance`).
5. **Local explanation** (the core feature): filter subjects (cohort, true label, correct/incorrect), pick a subject,
   show its predicted probability, true label, held-out fold, a waterfall chart (plotly) and a table of top
   contributing taxa with their abundances. Optional: two subjects side by side.
6. **SHAP-PCA & subgroups**: PCA of SHAP values vs PCA of abundances side by side; colour by label, predicted
   probability, cohort or any metadata column; top-N loading arrows; elbow + silhouette plot; choose k; cluster
   case subjects; cluster summary table and stability (ARI).
7. **Download**: a zip with all tables (TSV), figures (PNG) and a YAML config that reproduces the run with
   `mbxai local` (reproducibility from the UI).

Performance: cache heavy calls with `st.cache_data` keyed on data hash + parameters; show progress with spinners;
in the app default to RF `n_estimators=300` (make it configurable via `model_kw` without changing the CLI default) and
warn when n > 2000 samples.

Tests (`tests/test_app.py`, using `streamlit.testing.v1.AppTest`): the app starts without exceptions; the demo flow
(Data → Local explanation) runs on simulated data; each page renders without exceptions after the demo data are loaded.

### M4: Other diseases
- Generalise `scripts/export_curatedMetagenomicData.R` with an optional second argument for the case condition
  (default `CRC`, so the current command and output stay identical), e.g.
  `Rscript scripts/export_curatedMetagenomicData.R data/cmd_ibd IBD`.
- Add `configs/ibd_curatedMetagenomicData.yaml` (and optionally UC / Crohn's variants via a subset on the disease
  column). **Do not invent study names.** You cannot run R here, so use placeholders like
  `<STUDY_NAME_FROM_studies.tsv>` with a comment telling the user to fill them in from `studies.tsv`, and list this
  under "Sofyan must verify" in MORNING_REPORT.md.
- Make sure the cirrhosis (MLRepo) and T2D configs work with `mbxai local` (oof scheme for cirrhosis, single cohort).

### M5: Packaging and CI
- `Dockerfile`: `python:3.12-slim`, install `.[app]`, non-root user, `EXPOSE 8501`, healthcheck on
  `/_stcore/health`, `CMD streamlit run app/streamlit_app.py --server.address=0.0.0.0`. Add `.dockerignore`
  (data/, results/, .git, caches).
- `.github/workflows/ci.yml`: in the `checks` job install `".[dev,app]"` and include `app` in the ruff paths; add a
  `docker` job that only builds the image (no push). Do not change the existing `real-data` job.
- Extend `scripts/check_public_safety.py` only if a new file type needs it; never weaken it.

### M6: Docs and morning report
- README: a short "Web app" section (run locally, run with Docker, one screenshot placeholder path
  `docs/images/webapp_local.png` that Sofyan will add), a sentence linking this work to the future-work section of
  Rynazal et al. 2023, and an authorship note: *the web app was developed with AI-assisted coding*.
- Finish `MORNING_REPORT.md` (format in AGENTS.md).

## 5. Acceptance criteria

```bash
pip install -e ".[dev,app]"
ruff check src tests scripts app
pytest -q
python scripts/check_public_safety.py
mbxai simulate --out data/simulated && mbxai local configs/simulated.yaml --out results/local_sim
streamlit run app/streamlit_app.py      # demo flow works end to end in a few minutes on a laptop
docker build -t mbxai-app .             # if docker is available; otherwise note it in the report
```

All existing tests pass unchanged, and `mbxai run configs/simulated.yaml` still works.
