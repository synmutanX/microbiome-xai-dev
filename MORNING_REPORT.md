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
| M6 Docs and morning report | done | 5591f0d |
| M7 Transfer safeguards (fold AUROC, confounding warnings, per-cohort mode, explainer option) | done | 08a57cf |
| M8 Validation against the paper reproduction | partial (script done, real-data run blocked) | 119b797 |
| M9 Browser-test fixes (per-panel PCA axes, waterfall zero-count, no usage stats) | done | (pending) |

Every commit went through the full quality gate: `ruff check src tests scripts app`, `pytest -q`
(67 tests, ~92 s after M7), `python scripts/check_public_safety.py`. No existing test was modified or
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
mbxai local configs/t2d_sweden_china.yaml --out results/local_t2d_pc --per-cohort   # M7: PCA per cohort
python scripts/compare_with_rynazal2023.py   # M8: needs ../shapmat_tutorial/data/curatedCRC.csv (see Blocked)
mbxai local configs/cirrhosis_china.yaml --out results/local_cirrhosis_int --explainer interventional  # M7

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
9. **T2D LODO: the k = 4 clusters were a pure cohort artefact, not disease subgroups** — cluster 1 was all
   65 China cases and clusters 2–4 all Sweden (Cramér's V 1.00, purity 100%), on a model whose held-out
   AUROC was 0.49. The bootstrap ARI of 1.0 (noted before M7 existed) was a symptom of that perfect
   separation, not evidence of stable subgroups. The M7 warnings now catch this automatically
   (`mbxai local configs/t2d_sweden_china.yaml` prints both warnings plus the crosstab), and per-cohort
   mode is the honest way to look for subgroups in that data.
10. **M7 thresholds were taken from your instruction**: warn at held-out AUROC < 0.65 (pooled OR any fold),
    confounding at Cramér's V > 0.5 or any cluster > 90% from one cohort. All are function parameters
    (`transferability`, `cluster_cohort_association`) if you want different cutoffs. Demonstrated live:
    `mbxai local configs/t2d_sweden_china.yaml --out results/local_t2d` now prints both warnings
    (pooled AUROC 0.49, min fold 0.48; Cramér's V 1.00, cluster 1 = 100% China) plus the crosstab; the
    cirrhosis single-cohort run stays warning-free. The simulated demo data itself triggers the
    confounding warning (V 0.75 — its cohort baselines are strong by construction), which is a good
    showcase for the per-cohort mode.
11. M7 "interventional" = the paper's setting: TreeSHAP with an Independent masker over the explained
    held-out set (transformed space), `max_samples=len`. Additivity error stays ≤ ~1e-8 (reported 0.0 after
    rounding). The L1-logistic keeps its LinearExplainer in both modes (background-based by construction).
12. **M8 comparison numbers are pending your data**: the script was validated on a synthetic stand-in
    (importance Spearman 0.71–0.81, PC1 |ρ| 0.90–0.97, Procrustes disparity ≤ 0.07, ARI 0.0–0.82 across five
    synthetic studies) — those numbers say the machinery works, nothing about the paper. Run it on the real
    CSV and judge the four metrics against the expected-differences section it writes. Its
    `n_shared_taxa` counts only taxa with nonzero SHAP on at least one compared sample (the paper's own
    convention), so the gap vs the reference's species count is the prevalence filter at work.
13. **M9 fixed two browser-visible defects** (found with the cirrhosis dataset): the SHAP-PCA panels now
    have per-panel axis ranges (before, one shared range made every SHAP point collapse into a dot at
    (0, 0) with labels at abundance-scale positions) and loading arrows start at the data origin with the
    text pushed 15% past the tip plus a hover marker per loading (arrow tails previously never left the
    text position). "other N taxa" in waterfalls now counts only the subject's non-zero SHAP taxa.
    Re-check both in a browser: the cirrhosis SHAP panel should spread out, arrows should radiate from
    the origin, labels readable (hover any x-marker for the taxon and its loadings).

## Blocked / known issues

- **docker is not installed on this machine**, so `docker build` could not run. The new CI `docker` job
  builds the image on GitHub once the branch is pushed. Locally the image was assembled with **Apptainer**
  (pull `python:3.12-slim` → sandbox → fakeroot `RUN` steps → SIF) — see PROGRESS.md M5 for the outcome.
- **M8 real-data comparison blocked: `../shapmat_tutorial/data/curatedCRC.csv` is not on this machine**
  (no `shapmat_tutorial/` directory anywhere under ~/project; `results/rynazal2023` also absent, so the
  earlier reproduction ran elsewhere). `scripts/compare_with_rynazal2023.py` is complete and was validated
  mechanically on a synthetic stand-in CSV in /tmp (never inside the repo): 5 studies, deterministic,
  all 7 outputs written, missing-data path exits 2 with instructions. The moment the CSV is placed at the
  default path, `python scripts/compare_with_rynazal2023.py` produces the real numbers
  (per-study AUROC both pipelines, mean-|SHAP| Spearman, PC1/PC2 + Procrustes agreement, k=4 ARI,
  M7 warnings, expected-differences markdown).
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
- M7: fold/cohort AUROC + case-fraction diagnostics everywhere (JSON, CLI, app); transfer warning on pooled
  OR any-fold AUROC < 0.65; cluster-cohort confounding via Cramér's V / 90% purity with the crosstab shown;
  per-cohort PCA+clustering mode (CLI `--per-cohort`, app toggle); `--explainer path_dependent|interventional`
  options added as behaviour-preserving optional kwargs; `recluster_cached` no longer recomputes held-out SHAP
  when only k changes.
- M9: per-panel axis ranges and per-panel arrow scaling on the PCA page; loading arrows anchored at the
  data origin with text pushed 15% past the tip + hover markers (both "offset" and "hover-only");
  "other N taxa" counts only the subject's non-zero SHAP taxa; "Taxa shown" is a display-only control
  (5–30) that does not re-run held-out SHAP; `.streamlit/config.toml` (headless, no usage stats) also
  COPYed into the Docker image.
- M8: paper validation script imports `reproduce_rynazal2023.py` via importlib (never modified); one
  `run_local` call with `explainer="interventional"` and seed 0 (the paper's rf seed); PCA-sign-invariant
  |Spearman| + Procrustes for the score comparison; synthetic stand-in CSV kept in /tmp; the demo data's
  confounding warning now carries an intentional-demo note with a one-click switch to per-cohort mode.

## Suggested next steps

0. Place `curatedCRC.csv` at `../shapmat_tutorial/data/curatedCRC.csv` and run
   `python scripts/compare_with_rynazal2023.py` — the M8 validation numbers (see item 12).
1. Fill the IBD study names, run the two R export commands, and re-run
   `mbxai local configs/ibd_curatedMetagenomicData.yaml --out results/local_ibd`.
2. Add `docs/images/webapp_local.png` (screenshot of the Local explanation page).
3. Push `feat/webapp` and open a PR (only with your approval) — CI will run the checks with the `app`
   extra and build the Docker image.
4. Revisit `use_container_width` when raising the streamlit floor; consider the agent API for headless
   app tests.
