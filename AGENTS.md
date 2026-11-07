# AGENTS.md: overnight unattended run

You are working **unattended overnight** on the `microbiome-xai` repo (Python package `mbxai`).
Sofyan, the owner, is asleep. The task is in `SPEC.md`. Work through milestones M0–M6 in order.

## 1. Never wait for a human
- Do **not** ask questions and do not use any ask/confirm tool. Nobody will answer until morning.
- When something is ambiguous, pick the most reasonable option, write it in `DECISIONS.md`
  (`- [M#] decision | alternatives considered | why`), and keep going.
- Keep a todo list for the milestones and do not stop while items are still open.

## 2. Git rules
- Work only on branch `feat/webapp`. Never commit to, merge into, or reset `main`.
- **Do not push.** Do not rewrite history (no `--force`, no `rebase -i`, no `reset --hard` on commits already made).
- Commit after every milestone and whenever a meaningful chunk is green. Message format:
  `M1: add held_out_shap with LODO and OOF schemes`.
- Commit only after the quality gate passes.

## 3. Quality gate (run before every commit)
```bash
ruff check src tests scripts app     # drop "app" until the folder exists
pytest -q
python scripts/check_public_safety.py
```
- Never delete, skip, xfail or loosen an existing test to make the gate pass.
- Never change the signature or behaviour of existing public functions. Add new functions instead.
- If `check_public_safety.py` flags a term from the private denylist (for example in a citation), do **not** edit
  `.public-safety-denylist` or the checker. Shorten the text instead (e.g. "Rynazal et al. 2023, Genome Biology 24:21")
  and note it in DECISIONS.md.

## 4. Things you must not do
- Commit anything under `data/` or `results/`, large files, notebooks outputs, or credentials.
- Use `sudo`, install system packages, or install Python packages other than those already in `pyproject.toml`
  plus `streamlit` and `plotly` (the `app` extra). If you think you need another package, write it in DECISIONS.md and
  find a way without it.
- Download more than ~50 MB or run R / Bioconductor. MLRepo (~4 MB) is fine.
- Modify `scripts/reproduce_rynazal2023.py`, `scripts/plot_rynazal2023.py` or `notebooks/`.
- Invent facts: study names, dataset contents, citations, or results numbers. Use clearly marked placeholders.

## 5. When stuck
- If the same error survives **3 attempts**, stop on that item: revert its uncommitted changes
  (`git checkout -- <files>` / `git stash`), write it under "Blocked" in `MORNING_REPORT.md` with the error and what
  you tried, and move to the next item or milestone.
- Prefer a smaller, working, tested feature over a larger, broken one.

## 6. Keep runs cheap and fast
- Tests use simulated data with small settings (few taxa, ≤2 CV repeats, small `n_estimators`). The full test suite
  should stay under ~3 minutes.
- Don't re-read large files repeatedly; don't print huge DataFrames.

## 7. Scientific guardrails
- No leakage: every filter/transform is fitted inside the training fold (use `make_model` pipelines). Every sample's
  SHAP values and probability come from a model that did not see that sample.
- State the output space of SHAP values (probability for RF, log-odds for L1-logistic) in tables, plots and the UI.
- Default to the paper's choices (PCA on correctly predicted subjects, unscaled PCA, k-means on case subjects with
  k=4), but make them visible options and explain them in one line each in the UI.
- The UI must say clearly: research use only, not a diagnostic; SHAP explains the model, not the biology.

## 8. Code style
- Match the existing code: Python ≥3.11, type hints, pandas DataFrames indexed by sample ID, ruff config in
  `pyproject.toml` (line length 130), module docstrings that explain *why*, small pure functions.
- `app/` contains UI code only; logic lives in `src/mbxai/` (`local.py`, `service.py`).

## 9. Progress files
- `PROGRESS.md`: append one short entry per milestone (what was done, commit hash, gate status).
- `MORNING_REPORT.md`: finish it as the very last step, in this format:

```markdown
# Morning report
## Status
| Milestone | Status (done / partial / blocked) | Commit |
## How to try it
(exact commands)
## Sofyan must verify
(scientific and factual points a human must check: e.g. placeholder study names, additivity tolerances,
 any deviation from the paper's settings)
## Blocked / known issues
## Decisions (summary of DECISIONS.md)
## Suggested next steps
```

When M6 is done and the gate is green, stop.
