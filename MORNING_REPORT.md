# Morning report

## Status

| Milestone | Status (done / partial / blocked) | Commit |
|---|---|---|
| M0 Baseline | done | efa36af |
| M1 Library `src/mbxai/local.py` | done | 85b67b9 |
| M2 Service layer + `mbxai local` CLI | done | 7baf63a |
| M3 Streamlit app | done | 3038a57 |
| M4 Other diseases (R export, IBD config, cirrhosis/T2D smoke) | done | 3339af3 |
| M5 Packaging and CI (Dockerfile, .dockerignore, ci.yml) | done | b03297b |
| M6 Docs and morning report | done | (final commit of the night) |

Every commit went through the full quality gate: `ruff check src tests scripts app`, `pytest -q`
(48 tests, ~81 s at the end), `python scripts/check_public_safety.py`. No existing test was modified or
loosened; no existing public function changed signature or behaviour.

## How to try it

```bash
# library + CLI (tests, simulated end to end)
pip install -e ".[dev,app]"
pytest -q
mbxai simulate --out data/simulated && mbxai local configs/simulated.yaml --out results/local_sim

# real public data (~4 MB download)
mbxai fetch-mlrepo --out data/mlrepo
mbxai local configs/cirrhosis_china.yaml --out results/local_cirrhosis   # single cohort -> oof
mbxai local configs/t2d_sweden_china.yaml --out results/local_t2d        # two cohorts -> lodo

# web app: pick "Load demo data" on the Data page (offline), then Local explanation -> Run
streamlit run app/streamlit_app.py

# container
docker build -t mbxai-app . && docker run -p 8501:8501 mbxai-app
```

## Sofyan must verify

1. **IBD study names are placeholders.** `configs/ibd_curatedMetagenomicData.yaml` uses
   `<STUDY_NAME_FROM_studies.tsv>` (and cohort names "IBD cohort 1/2/3 (fill from studies.tsv)"). Run
   `Rscript scripts/export_curatedMetagenomicData.R data/cmd_ibd IBD`, read `data/cmd_ibd/studies.tsv`,
   and replace them. No study names were invented.
2. **The R export script was never executed** (no R/Bioconductor on this machine). The diff is minimal
   (optional second argument, default `CRC`) and was reviewed line by line: the previous command and its
   output are code-identical. Still, run both commands once with R.
3. The commented-out UC / Crohn's variant in the IBD config subsets on a `disease` metadata column with
   values `IBD_UC` / `IBD_CD` — column name and values are UNVERIFIED placeholders; check `metadata.tsv`.
4. `docs/images/webapp_local.png` referenced in the README does not exist — add a screenshot of the
   Local explanation page.
5. The app was verified headlessly: `streamlit.testing.v1.AppTest` (start, demo flow, all 7 pages) and a
   real `streamlit run` server whose `/_stcore/health` answered `ok`. No browser screenshots were taken.
6. `describe_clusters` ranks a cluster's top taxa by **|mean SHAP|**; the paper's notebook sorted signed
   means (case-pushing taxa only). Deliberate, documented in the docstring.
7. Additivity (`base + ΣSHAP = output`) is exact in every check: tests use atol 1e-4, and the CLI runs on
   simulated, cirrhosis and T2D data all reported `additivity_max_abs_error` 0.0.
8. The CLI waterfall "example" subject is chosen deterministically: the highest-probability correctly
   predicted case subject (fallback: highest-probability case).
9. On the T2D LODO run, bootstrap cluster stability came out ARI = 1.0 (mean over 50 re-clusterings) —
   plausible for well-separated groups, but worth a look.

## Blocked / known issues

- **docker is not installed on this machine**, so `docker build` could not run. The new CI `docker` job
  builds the image on GitHub once the branch is pushed. Locally the image was assembled with **Apptainer**
  (pull `python:3.12-slim` → sandbox → fakeroot `RUN` steps → SIF) — see PROGRESS.md M5 for the outcome.
- streamlit 1.67 shows a deprecation warning for `use_container_width=True`; the `app` extra's floor is
  `streamlit>=1.40`, which predates the replacement argument. Cosmetic; revisit at the next bump.
- `elbow_silhouette` raises if there are fewer correctly-predicted case subjects than the largest k
  (degenerate data only; demo and real data are unaffected).
- Streamlit's agent-API endpoint is disabled by default, so the app contents could not be fetched as JSON
  over HTTP; AppTest is the automated surface.

## Decisions (summary of DECISIONS.md)

- uv used for the editable install (venv has no `pip`); no new packages beyond `streamlit` + `plotly`.
- `shap_with_base` keeps `explain.shap_for_model`'s explainer conventions (path-dependent TreeExplainer /
  LinearExplainer); additivity verified exact in both output spaces.
- `held_out_shap(**model_kw)`: make_model kwargs go to `make_model`, anything else (e.g. `n_estimators`)
  to the classifier step via `set_params` — no public signature changed.
- `mbxai local --scheme auto` (lodo ≥2 cohorts, else oof); CSV uploads converted once to temp TSVs;
  `download_mlrepo` lives in the service, `cmd_fetch` keeps its clean one-line error.
- App default RF trees 300 (CLI default 500 unchanged); cached app runners keyed on a data fingerprint +
  parameters; uploads/demo in a per-session temp dir; MLRepo cached in `~/.cache/mbxai` (outside the repo).
- IBD config ships placeholders; UC/Crohn's variant commented out.

## Suggested next steps

1. Fill the IBD study names, run the two R export commands, and re-run
   `mbxai local configs/ibd_curatedMetagenomicData.yaml --out results/local_ibd`.
2. Add `docs/images/webapp_local.png` (screenshot of the Local explanation page).
3. Push `feat/webapp` and open a PR (only with your approval) — CI will run the checks with the `app`
   extra and build the Docker image.
4. Revisit `use_container_width` when raising the streamlit floor; consider the agent API for headless
   app tests.
