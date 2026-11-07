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
