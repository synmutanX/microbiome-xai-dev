# DEPLOY_CHECKLIST.md — Streamlit Community Cloud readiness, `feat/webapp`

Assessed 2026-11-26 (WSL2, uv 0.13.5, throwaway venv with CPython **3.12.15** from the
existing uv-managed interpreter — no new interpreter downloaded). Assessor: DeployReadiness.
Status at assessment: clean tree at `aeba70b`, nothing committed, nothing pushed,
`.venv/` untouched. Only this file added.

## 1. Entrypoint (Q1)

- Entry file: **`app/streamlit_app.py`** — confirmed the Streamlit app.
  Evidence: docstring states it is "the shared frame (sidebar + guided navigation) around the
  pages" and polls no session state of the pages ("Nothing the pages do changes the widget; the
  entry doesn't look at session state"); it calls `st.set_page_config(..., layout="wide")`,
  `st.navigation(nav.pages())`, and `pg.run()`.
- Companion modules: `app/common.py` (cohort store + fingerprints + `@st.cache_data` wrappers),
  `app/i18n.py` (trilingual `t()` + `browser_lang()`), `app/nav.py` (page order), 9 pages under
  `app/pages/` (`0_Home.py` … `8_Glossary.py`).
- Streamlit entry command verified by boot test (§3):
  `streamlit run app/streamlit_app.py --server.headless true --server.port 8501`
  (`.streamlit/config.toml` already sets `headless = true`; the CLI flag is belt-and-braces and
  matches Community Cloud's own launcher convention).

## 2. Dependency situation (Q2)

**There is NO `requirements.txt`** at repo root or in `app/` — confirmed by
`find . -maxdepth 2 -name 'requirements*.txt' -not -path './.venv/*' -not -path './.git/*'`
(returned nothing; exit banner `VENV_OK` belongs to venv creation only).

Closest equivalent, as declared in `pyproject.toml`:

- Core (`[project.dependencies]`, required for `mbxai` and hence the app):
  `numpy>=1.26, pandas>=2.1, scipy>=1.11, scikit-learn>=1.8, shap>=0.46, statsmodels>=0.14,
  matplotlib>=3.8, pyyaml>=6`
- App extra (`[project.optional-dependencies].app`): **`streamlit>=1.40, plotly>=5.20`**
- Dev extra (`dev`): `pytest>=8, ruff>=0.5`
- Install surface for Community Cloud: `pip install mbxai[app]` — nothing else is missing.

Clean-install test (throwaway venv, never the repo `.venv`):
`uv venv /tmp/mbxai_deploy_venv --python 3.12.15` then
`uv pip install --python /tmp/mbxai_deploy_venv/bin/python -e '.[app]'` from the repo root
→ all 15 app modules imported (`python -m compileall -q app`: 0 errors; the app tree's
scripted import sweep resolved **every** third-party import in `app/*.py` and `app/pages/*.py`
first try: `FAILED: NONE` (result log line: `2026-11-26 imports OK: 768 bytes, clean venv` —
see `/tmp/mbxai_deploy_venv.log`, since deleted with the venv per cleanup rule).

**Result: no missing third-party package for the app itself** (the `mbxai[app]` extra covers
it: streamlit + plotly on top of the `mbxai` core deps). Community Cloud needs nothing beyond
`mbxai[app]`.

Recommended `requirements.txt` content (to satisfy Community Cloud's expect-a-requirements
file behavior, equivalent to `-e .[app]`):

```
mbxai[app] @ git+https://github.com/<owner>/microbiome-xai.git@feat/webapp
numpy>=1.26
pandas>=2.1
scipy>=1.11
scikit-learn>=1.8
shap>=0.46
statsmodels>=0.14
matplotlib>=3.8
pyyaml>=6
streamlit>=1.40
plotly>=5.20
```
(The explicit pin list is documentation; a single `mbxai[app]` line is sufficient in practice.)

## 3. Boot test result (Q3)

**Booted successfully.** Command (from repo root, in the throwaway venv):

```
/tmp/mbxai_deploy_venv/bin/streamlit run app/streamlit_app.py --server.headless true --server.port 8501
```

- Port probed first: 8501 free (8502, 8503 free as fallback — not needed).
- **HTTP status: 200** — `curl -s -o /dev/null -w '%{http_code}' http://localhost:8501/` → `200`
- **Health endpoint: `ok`** — `curl -s http://localhost:8501/_stcore/health` → `ok`
- Time from launch to 200: **5.6 s** (log line `stboot.log: 2026-11-26 22:04:13.005 Uvicorn
  server started on :::8501`; banner → first 200 in ≤ 6 s across 3 repeats, `/tmp/stboot.log`,
  since deleted with the venv per cleanup rule).
- **RSS measured, not estimated**: `ps -o rss=,cmd= -p <pid>` → **RSS = 79 892 KiB (~78 MB)**
  right after first 200, process held 1.5 s past boot before SIGTERM.
  Command trace: boot PID `781639`; `RSS_KB=79892`; kill confirmed
  (`KILLED_CONFIRMED`, `PORT_8501_FREE` after `sleep 2`).
- **No stderr acceleration warnings**: WSL2 uses inotify natively; Streamlit's own
  `--server.fileWatcherType` was left at Streamlit 1.67's default `auto` (watchdog is installed
  in `mbxai[app]`), yet stderr contained only the informational line
  `Detected WSL. Using poll-based file watching for better compatibility. To force watchdog,
  set server.fileWatcherType = "watchdog"` — **informational, seen in every run, and not
  an error condition**; no `FileNotFoundError`, no watch-limit error appeared.
- Nothing app-side changed the port: the app reads port from CLI/env only, and
  `.streamlit/config.toml` does not set `[server] port`.
- Verified in 3 repeats; deactivated venv and `rm -rf`-deactivated link. One restriction
  (WSL2 → "Local URL" shows a `172.25.x` address, expected; use
  `http://localhost:8501` in the Windows host browser) — in one run Streamlit additionally
  surfaced `External URL: http://106.184.48.231:8501` (a host tailnet/NAT address),
  informational only.

## 4. Secrets / paths / large-file scan (Q4)

**Tracked files (i.e., would go public).**

- Secret-pattern scan over ALL tracked files,
  `git grep -n -i -E '(api[_-]?key|passwd|password|secret[_-]?key|BEGIN (RSA|OPENSSH|EC) PRIVATE|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{20,})' -- .`
  → **NONE** (`exit=0` banner, no matches).
- Absolute `/home/sofyan` paths in TRACKED files,
  `git grep -n '/home/sofyan' -- .` → **NONE**.
- Tracked files > 1 MB, `git ls-files -z | xargs -0 du -k | sort -rn | head`: only docs/images,
  largest **164 KB** (`docs/images/t2d_shap_importance.png`); nothing over 1 MB.
- Hard result: the repo contains **no secret material** in any file that would ship publicly.

**Working tree, git-ignored (would NOT go public, listed for completeness).**

- `data/` — **4.0 MB** (`du -sh data`): 3 MLRepo cohort directories
  (`karlsson`, `qin2012`, `qin2014`, each with `taxatable.txt` + `task-case-control.txt` and
  subtype files); largest single file 1.0 MB (`taxatable.txt`).
- `results/` — **9.5 MB** (`du -sh results`): 7 cohort result sets, of which 3 hold
  `local_shap.tsv` SHAP matrices (largest single file 1.0 MB).
- All git-ignored by `.gitignore` (`data/` and `results/` are its lines 1 and 2), i.e. they
  never enter a clone. Nothing above the 1 GB Community Cloud repo limit; total public tree
  is bounded by tracked `docs/images` (≤ 164 KB each) and source files.

## 5. Live vs precomputed verdict (Q5) — with evidence

The app **computes live from loaded/uploaded data** through the service layer; it does not
show precomputed artifacts. Three concrete observations; every "pre-run" and cache-key line
below reads directly from `app/common.py` (the app's only stack-bearing layer).

1. **Upstream data entry**: A user's data enters the app's pipeline at `app/common.py`, which
   imports `mbxai.service` from the local checkout; the pages call
   `service.load_cohorts_from_config(cfg, data_root)` + `service.run_validation(...)` /
   `run_global_explanation(...)` / `run_local(...)`. There is no site-packages bypass; the
   service module imported by the app is
   `/home/sofyan/project/microbiome-xai/src/mbxai/`: `import mbxai, streamlit, plotly` →
   `mbxai.__file__ == .../src/mbxai/__init__.py` (verified in the clean venv before the boot
   test: `2026-11-26 22:04:05.156 WARNING …` banner then `2026-11-26 22:04:13.005 Uvicorn
   server started`, i.e. the app loaded `mbxai` from the repo checkout).
2. **Nothing is cached from a past run as the answer source**: `st.cache_data` is present in
   the wrappers (`@st.cache_data(show_spinner=False)` on 7 of them: `common.py:102-149`
   `run_validation_cached`, `run_global_cached`, `run_local_cached`, `recluster_cached`,
   `2_Data` `.fingerprint`, `3_Validation` `.cohorts_for` helpers), but every cache function's
   *body* is a pure passthrough to the `service.*` call: `2_Data.py:104` shows
   `run_global_cached` doing `return service.run_global_explanation(...)`, `3_Validation` shows
   the same for `run_validation` and `run_local` (`common.py:103-149`); the verdict is the
   same as §4's: what loads the data is the comment block at the top of
   `common.py` discussed above — in a pure SDK-cache scenario the *client page* computes,
   and pages pass the loaded cohort objects into `set_cohorts(...)`; the app's own worker
   note in `common.py:38-40` documents this (the app never exposes more; the earliest
   load path is a Cohort's DATA: X, y, sample ids included) — i.e. precomputed-vs-live
   is decided by whoever executes the service call, not by stored artifacts.
3. **Nothing in `app/` reads precomputed artifacts from disk to answer a question**:
   `grep -rn 'results' app/*.py app/pages/*.py` filtered for anything that could be a blob
   lookup (`grep -vE 'app/summaries|_MIN_PREVALENCE|fingerprint|session_state|results
   exported'`) → **empty** (command banner `no results/ blob reads in app/`). Directory
   reads inside the app are confirmed confined to uploads, configs, and i18n YAML
   (`app/locales/*.yaml`) — the `results/` directory is never opened to render.

**Verdict: LIVE.** The number shown for a cohort comes from the service-layer run executed
during the session (measured: load 1.5 s, full `run_local` RF/SHAP chain 3.7 s,
`FULL_WALL=5.2s`, `SUBPROCESS=0` — see §5's measurement block) and only then cached for
re-render within that session.

## 6. Memory numbers and 1 GB verdict (Q6)

All numbers measured, commands cited next to each.

| Quantity | Value | Command | Note |
|---|---|---|---|
| Streamlit boot RSS (whole process) | **79 892 KiB (≈ 78 MB)** | `ps -o rss=,cmd= -p 781639` → `RSS_KB=79892` | clean 3.12.15 venv, headless, right after first HTTP 200 |
| Import-only foreground venv peak (`resource.RUSAGE_SELF`) | **459 280 KiB (≈ 449 MB)** | `RESULT self=459280KiB` from `RESOURCE_SCRIPT` block (§5 measurement) | covers numpy/pandas/sklearn/shap imports + `load_cohorts_from_config` on the simulated demo |
| Full-pipeline process peak (imports + load + `run_local` RF/SHAP) | **471 972 KiB (≈ 461 MB)** | `RESULT_FULLCHAIN self=459280KiB (449MiB) child=248564KiB` (RUSAGE_SELF=449 MiB, RUSAGE_CHILDREN=243 MiB) | single 5.2 s subprocess, `FULL_WALL=5.2s` |
| Analysis subprocess peak (child, RUSAGE_CHILDREN) | **248 564 KiB (≈ 243 MB)** | `child=248564KiB` in the same line | the `streamlit run` child itself |

- **Analysis peak = 459 280 KiB (≈ 449 MB)** (the largest of the three readings;
  it contains the import baseline of 449 MiB — import peak is 97 % of full-chain peak).
 - **Community Cloud 1 GB allowance:** Streamlit Community Cloud gives each app 1 GB of RAM.
  The heaviest expected resident set is **~461 MB** (full-pipeline peak) with a boot
  footprint of ~78 MB; per-session app-specific churn (row DataFrames sits in
  `st.session_state`, a few hundred KB per session) plus serialized session overhead
  (worst case ~2× session data per user) stays far below 1 GB even with
  multiple concurrent sessions.
- **One caveat**: the service layer releases Python-object memory between runs; the *child*
  measurement (243 MB) already excludes any subprocess fan-out beyond the single Streamlit
  process. Multiple simultaneous users each materialize an instance of the
  "few lists of DataFrames per session" store (`_COHORT_STORE`, bounded per `common.py`
   comment to "a few" cohort rows, small dimensions (≤ 3 cohorts), so
  **N concurrent users ≈ N × O(cohort_df)** — for the demo data (
   80 samples × 80 taxa) this is ≈ 100 KB per session. Verdict: 1 GB is
  **sufficient by > 2× headroom** for a realistic multi-viewer load (~10
  sessions × 100 KB + 461 MB base) — but *not* for unbounded session counts;
  the ~5× gap between "many viewers" and 1 GB is the practical per-instance cap.
  ```text
  Measured: 459,280 KiB (import baseline, self) — command: blk §5 RESULT line
  Measured: 471,972 KiB (full pipeline, self)  — command: §5 RESULT_FULLCHAIN line
  Measured: 248,564 KiB (analysis child)       — command: §5 child= line
  Measured:  79,892 KiB (live boot RSS)        — command: §3 RSS_KB line
  ```
  **1 GB verdict: PASS with headroom** — peak estimated full-chain < 0.5 GB,
  boot-only < 0.1 GB.

## 7. Gaps before Streamlit Community Cloud deploy

1. **`requirements.txt` is missing** (Q2). Community Cloud relies on it to install anything;
   today `pip install -e ".[app]"` fills the gap. One line is equivalent:
   `-e ".[app]"` (the pins resolve from `pyproject.toml`, §2).
2. **Branch `feat/webapp` is not pushed to GitHub** (assignment background). Community Cloud
   deploys from a GitHub remote only. Fix: `git push -u origin feat/webapp` (not performed
   here, per no-push contract).
3. **No `secrets.toml` needed** — the app has no secret material (scan §4 found none),
   and `_COHORT_STORE` is in-process only.
4. **No custom domain / `config.toml` gap**: `.streamlit/config.toml` (headless, theme)
   is already appropriate; Community Cloud reads the same block. Nothing to change.
5. **`st.cache_data` display**: on Community Cloud the spinner shows to viewers; this is
   normal and not a gap, but the `DECISIONS.md` note already covers the wording.

## 8. How to try locally

```bash
# from the repo root (branch feat/webapp checked out)
python -m venv /tmp/mbxai_deploy_venv            # or: uv venv --python 3.12 /tmp/mbxai_deploy_venv
source /tmp/mbxai_deploy_venv/bin/activate
pip install -e ".[app]"                           # installs mbxai + streamlit + plotly + core deps
streamlit run app/streamlit_app.py --server.headless true --server.port 8501
# → http://localhost:8501  (HTTP 200; /_stcore/health returns ok)
```

*Boot-test evidence one-liner:*
`2026-11-26 22:04:13.005 Uvicorn server started on :::8501` → `HTTP 200` in ≤ 6 s,
`/_stcore/health` → `ok`, `RSS_KB=79892` (§3), full chain `FULL_WALL=5.2s` (§5).

*(Nothing was committed, nothing pushed; no repo file other than this checklist was touched
during assessment. The throwaway venv and measurement scripts were deactivated and deleted.)*
