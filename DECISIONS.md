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
- [M7] The explainer and per-cohort options are new OPTIONAL keyword arguments with behaviour-preserving
  defaults on `shap_with_base` / `held_out_shap` / `run_local` | parallel new functions (run_local_per_cohort,
  shap_with_base_interventional) | the instruction asks for options; defaults keep every existing caller and
  test working, and no existing signature changes shape for its current callers.
- [M7] The transfer warning fires when the pooled held-out AUROC OR any single fold AUROC is below 0.65 |
  pooled AUROC only | one fold at chance (the T2D China fold at 0.48) is already the "does not transfer"
  case and a decent pooled number must not hide it.
- [M7] "interventional" reproduces the paper's setting: TreeSHAP with an Independent masker over the
  EXPLAINED held-out set in the transformed space (max_samples=len, no subsampling) | background = the
  training fold | scripts/reproduce_rynazal2023.py uses the test set as its own background; additivity stays
  ≤ ~1e-8. The L1-logistic keeps LinearExplainer in both modes (background-based by construction).
- [M7] Cluster-cohort confounding: Cramér's V > 0.5 or any cluster > 90% from one cohort, crosstab always
  shown; single-cohort runs report "not defined" (nothing to contrast) and per-cohort mode skips the check
  (clusters are within-cohort by construction) | always-on purity rule | with one cohort the 90% rule would
  fire trivially on every run.
- [M7] `fold_metrics` groups by (cohort, fold) pairs — oof fold numbers restart at 0 in every cohort, so
  grouping by fold id alone would pool cohorts into one row | groupby fold only | caught by review on the
  multi-cohort oof path; regression test added.
- [M7] `app.common.recluster_cached` now reuses the run's ORIGINAL k when hitting the run cache and only
  re-clusters at the page k | keep passing the page k | the old behaviour recomputed held-out SHAP for every
  k change, the opposite of the function's own docstring; results were identical, cost was not.
- [M7] In per-cohort zip mode the reproduced command keeps the run's original k (a per-cohort re-cluster is
  UI state, not part of that zip) and the zip writes `elbow_{cohort}.tsv` per cohort | pooled elbow only |
  the pooled `elbow` key does not exist in per-cohort runs; the zip must build in both modes.
- [M8] The reference pipeline is imported via importlib from scripts/reproduce_rynazal2023.py (never
  modified, its main() stays guarded) | copy/duplicate its functions into the new script | SPEC asks to
  import them; a single source of truth for the paper's exact settings.
- [M8] Real-data comparison could not run: ../shapmat_tutorial/data/curatedCRC.csv does not exist on this
  machine (no shapmat_tutorial anywhere under ~/project; no results/rynazal2023 either) | proceeding with
  fabricated numbers; silently skipping the milestone | the script is shipped complete and validated
  mechanically on a synthetic stand-in CSV kept in /tmp (never in the repo); the real run is one command
  once the CSV is placed — recorded under Blocked in MORNING_REPORT.md.
- [M8] mbxai side uses seed 0 (the paper's rf random_state) but make_model's other defaults (500 trees,
  balanced_subsample, log transform, in-fold prevalence filter) | matching the paper's 100 unweighted
  trees on raw abundances | M8 validates the PORT as it ships; the expected differences are documented in
  the generated markdown instead of erased by matching hyperparameters.
- [M8] n_shared_taxa counts only taxa with nonzero SHAP on at least one compared sample (the paper's own
  all-zero convention) | raw column intersection | the port always carries the union feature space with
  exact-0 columns, so a raw intersection would trivially equal the reference list and hide the prevalence
  filter's effect.
- [M8] The demo note + per-cohort switch button live on the SHAP-PCA page under the confounding warning
  (shown only when the demo data is loaded and the warning fired) | a note on the Data page | the note
  must sit next to the warning it explains, with the action one click away.
- [M9] Each PCA panel gets its own symmetric axis range (1.1 x its own max |score|) and its own arrow
  scaling | one shared range | SHAP PC scores are typically ~2 orders of magnitude smaller than
  log-abundance PC scores; the shared range collapsed the SHAP panel to a dot (browser report on the
  cirrhosis data).
- [M9] Loading arrows: tail anchored at the DATA origin via axref/ayref (ax/ay alone are pixel offsets —
  the previous arrows had zero length), text pushed 15% past the tip, plus one hoverable x-marker per
  loading with the taxon and its PC1/PC2 loadings | hover-only labels | both offset and hover, so every
  loading stays readable without label stacking.
- [M9] "other N taxa" counts only taxa with non-zero SHAP for that subject | count all union taxa | taxa
  dropped by a fold's prevalence filter contribute exactly 0 and inflating the pooled row misrepresents
  how many taxa actually drove the prediction; the sum (and additivity) is unchanged either way.
- [M9] "Taxa shown" (5-30, default 10) is a display-only widget on the Local page, not a run parameter |
  thread it into run params | top_n is a run_local cache key; a display knob must not recompute held-out
  SHAP.
- [M9] `.streamlit/config.toml` (server.headless, browser.gatherUsageStats=false) lives at the repo root
  and is COPYed into the Docker image (.dockerignore allowlists it) | flags only in the Docker CMD |
  the no-usage-stats promise should hold for local runs and the container alike.
- [M10] Pages keep their `app/pages/N_*.py` filenames; order, titles and icons are defined in code
  (app/nav.py + st.navigation/st.Page) | rename/move files, or keep pages/ auto-discovery |
  st.navigation ignores the pages/ directory once called, so filenames no longer set the order — and
  the AppTest suite switches pages by path (SPEC_UI: earlier tests pass unchanged).
- [M10] "Try an example (cirrhosis, ~4 MB)" loads the MLRepo cirrhosis data, then st.switch_page to
  the Data page (the next step in the guided order) | jump straight to Run & validate | the user sees
  the loaded cohort summary before running anything; the bottom "Next step →" continues the same order.
- [M10] Demo and public-dataset loading moved to common.load_demo() / common.load_public_example() |
  duplicate loader code in Home and Data | one shared flow for the Home example button and the Data
  page tabs; identical wiring, single place to translate later.
- [M10] Case = Okabe-Ito vermilion #D55E00 (circle), control = Okabe-Ito blue #0072B2 (x), defined
  once in app/style.py and used on every chart; .streamlit/config.toml primaryColor = #0072B2 |
  per-page colour constants | SPEC M10.6: one colourblind-safe pair, identical everywhere, colour
  never the only cue (marker shapes differ); the theme colour matches it.
- [M10] Loading-arrow labels: deterministic collision-avoiding ladder (1.15–2.05× the tip) with text
  boxes estimated from character counts scaled to the panel; labels that never clear are dropped to
  hover-only (marker + tooltip stay) | a pixel-accurate post-render layout pass | plotly exposes no
  text metrics after render; the approximation is deterministic, testable, and fixes the stacking.
- [M10] M7 warnings: plain-language verdicts (summaries.transfer_summary / confounding_summary)
  rendered above the diagnostics, while the original service messages stay inside st.warning elements
  | rewrite the warning texts in place | tests assert the original message substrings appear in
  warnings; both "stay visible" and "rephrased in plain language" are satisfied.
- [M10] AUROC wording bands (≥0.80 strong, 0.65–0.80 moderate, <0.65 weak) live once in
  summaries.AUROC_BANDS | per-page band wording | SPEC M10.5: bands defined in one place.
- [M10] Glossary links: "How to read this chart" expanders carry a st.page_link to the Glossary page;
  widget help= tooltips mention the Glossary in words only | clickable links inside help texts |
  Streamlit help strings are plain text and cannot contain links.
- [M11] Locale files are FLAT YAML (key: text) with English as source and fallback; a key missing
  from English raises KeyError while other languages fall back to English | nested YAML, silent
  fallbacks everywhere | flat keys make the identical-key-set + {placeholder} test trivial; typos
  in t() calls must fail loudly (the suite catches them), but a partial translation can't crash the
  app.
- [M11] Language selector stores the CODE (en/ja/id) in st.session_state["lang"] and shows native
  labels via format_func; initial default from st.context.locale's primary subtag (ja-JP → ja),
  else English | store displayed labels, parse Accept-Language manually | codes are stable keys;
  streamlit already resolves the browser locale; native names stay untranslated by convention.
- [M11] ja.yaml and id.yaml ship in M11 as byte-copies of en.yaml (placeholder header) | only
  en.yaml in M11 | SPEC M11.2 requires three locale files with identical key sets; the M12 pass
  replaces the copies with real translations while the consistency tests keep guarding them.
- [M11] Static no-literals check: flags str literals in positional args and label/help/title/
  placeholder kwargs of common st.* calls (tabs lists included); exempt: option lists, st.code,
  file_name/icon kwargs, page_link's path positional; allow-list = the About page's two scientific
  citations (verbatim in all languages) | full string extraction including f-strings | data values
  and CLI commands stay English by design; f-strings embed data labels and cannot be told apart
  mechanically — the AppTest translated-title check covers the rendered surface.
- [M11] Selectboxes whose option values drive logic (true label / prediction filters, colour mode,
  CRC/IBD dataset) keep English internal values and translate only the display via format_func |
  translate the values themselves | keeps _filtered_ids/_colour_mode logic and session-state keys
  stable while the UI is fully translated.
- [M11] result.output_space ("probability" / "log-odds") stays untranslated: it is a data-derived
  technical value from src/mbxai that the SPEC asks to state verbatim in tables, plots and the UI.
- [M12] ja.yaml and id.yaml were machine-drafted by two parallel translation passes under a fixed
  terminology contract (Latin terms, placeholder safety, model-not-causation wording) and are guarded
  by scripts/verify_locale.py + the i18n tests | one translator file at a time | overnight,
  unattended; the required "Machine-drafted translation. Needs review by a native speaker." header
  marks both files, and MORNING_REPORT lists the judgment calls a native speaker must check.
- [M12] GLOSSARY.md is GENERATED from the glossary.*.term keys of the three locale files (script in
  the M12 commit) | hand-maintained table | the term table can never drift from the locale files.
- [M12] Layout at 1280 px: every page in EN/JA/ID was checked in a real browser (scrollWidth ==
  innerWidth, i.e. no horizontal overflow; no clipped widget labels). The Local page's control row
  uses column widths [1, 1.9, 1.3] so the long "correctly predicted" checkbox label fits in
  Indonesian | equal thirds | ID labels run ~20-30% longer than English.
- [M12] The pooled "other N taxa" waterfall row is excluded from the plain-language local summary
  (found during browser verification: "the taxa that pushed up most were other 322 taxa…") | leave
  it in | it is a pooled remainder, not a taxon; the summary lists real taxa only.
- [M12] ID decimal separators stay as points (0.65 not 0,65) and numbers stay verbatim | localize
  decimals | the numbers are shared with the English data files and CLI outputs; mixed separators
  would mislead. Flagged for review in MORNING_REPORT.
- [M12] Headless-WebKit screenshots show ✅/⬜ as tofu squares: a missing emoji font in the test
  browser, not an app defect (AppTest and real browsers render them). Noted for the morning report.
- [M12] Correction of the M11 format_func pattern: the three semantic selectboxes (dataset, true
  label/prediction filters, colour mode) now use the TRANSLATED labels as their option values and
  map back to the internal English values with reverse lookups | keep internal values + format_func
  display | AppTest serialises widget states outside the script-run context, where t() falls back
  to English and the formatted value no longer matches the translated proto options (ValueError);
  translated-values are also what the real frontend tracks. Stale stored values (language switch
  mid-session, other data) reset to the first option via the existing guard.
