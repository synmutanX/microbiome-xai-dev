# SPEC_UI: make the mbxai web app clearer, more attractive, and trilingual (EN / JA / ID)

Branch: `feat/webapp-ui`, created from `feat/webapp`. All rules in `AGENTS.md` still apply
(no questions, quality gate before every commit, no push, DECISIONS.md, MORNING_REPORT.md).
Milestones M10–M13 below replace "M0–M6" in AGENTS.md for this run.

## Who the app is for

Microbiome researchers and students who are **not** ML experts and may read English as a second language
(Japanese and Indonesian users in particular). After using the app they should be able to say, in their own
language: "the model predicted X for this subject, mainly because of taxa A, B, C, and I know how far to trust it".

## Non-goals

- No change to the science: `src/mbxai/local.py`, `service.py`, `explain.py`, `validate.py`, `models.py`
  keep their behaviour and signatures. UI only, plus pure helper functions for text (see M11).
- No new Python dependencies (pyyaml is already available; use it for locale files). No LLM calls, no web fonts
  loaded from external CDNs, no analytics.
- Data files, downloaded TSVs and column names in exported tables stay in English (reproducibility). Taxon names
  are never translated.

## M10: Clearer flow and visual design

1. **Navigation**: migrate to `st.navigation` + `st.Page` (available in streamlit ≥ 1.40) so page titles and
   icons can be set in code (needed for translated titles in M12). Order: Home → Data → Run & validate →
   Global explanation → Local explanation → Subgroups (SHAP-PCA) → Download → Glossary → About.
2. **Home page**: one-sentence value proposition, a 3-step "how it works" (1 Load data, 2 Run, 3 Explore),
   and a prominent **"Try an example (cirrhosis, ~4 MB)"** button that loads the MLRepo cirrhosis data and moves
   the user to the next step. Keep the offline demo as a secondary option.
3. **Progress indicator** in the sidebar showing which steps are done (data loaded / run finished), and a
   "Next step →" button at the bottom of every page.
4. **"How to read this chart"** expander under every chart (waterfall, PCA panels, elbow/silhouette, transfer
   matrix, importance bars): 2–4 plain sentences, no jargon without a glossary link.
5. **Automatic plain-language summaries** (template-based, deterministic) shown above each result, e.g.
   Local page: "The model gave subject LD.80 a 95% probability of cirrhosis. The taxa that pushed this
   prediction up most were A, B and C; the taxa that pushed it down most were D and E."
   Validation page: "Held-out AUROC 0.92 (95% CI 0.86–0.97): the model separates cases from controls well."
   with wording bands (e.g. <0.65 weak, 0.65–0.8 moderate, ≥0.8 strong) defined in one place.
   M7 warnings must stay visible and be rephrased in plain language too.
   Wording must describe the **model**, never causation ("the model relied on", not "is caused by").
6. **Visual design**
   - A theme in `.streamlit/config.toml` (`[theme]`): one primary colour, readable in both light and dark mode.
   - One colourblind-safe palette for case vs control used identically on every chart, plus different marker
     symbols so colour is never the only cue. Define colours in one module (`app/style.py`).
   - Metric cards for key numbers; raw tables moved into expanders ("Show table").
   - Fix the leftover cosmetic bug: loading-arrow labels on the PCA panels overlap at the centre. Show at most
     N labels at the arrow tips with collision-avoiding offsets, the rest on hover only.
   - Consistent number formatting (probabilities as %, AUROC with 2 decimals, p/ARI with 2 decimals).
7. **Glossary page**: SHAP value, base value, local vs global explanation, held-out / out-of-fold, LODO,
   AUROC, confidence interval, PCA, loading, k-means, silhouette, ARI, Cramér's V, prevalence filter,
   relative abundance. Each: one-line definition + one line "why it matters here". Link to it from tooltips
   and "How to read" texts.

## M11: Internationalisation infrastructure

1. `app/i18n.py`: `t(key, **kwargs)` returns the string for the current language with `str.format` placeholders;
   current language stored in `st.session_state["lang"]`; a language selector at the top of the sidebar
   (`English`, `日本語`, `Bahasa Indonesia`) that persists across pages. Default: English. If the browser locale
   is exposed by the installed streamlit version, use it as the initial default; otherwise English.
2. Locale files `app/locales/en.yaml`, `ja.yaml`, `id.yaml` with **identical key sets**. English is the source.
3. Every user-visible string in `app/` goes through `t()`: titles, labels, help texts, buttons, warnings,
   "How to read" texts, summaries, glossary, chart titles and axis labels, legend labels (e.g. "case"/"control").
   Dataset-specific labels coming from the data (e.g. "Cirrhosis", cohort names, taxa) stay as they are.
4. Plain-language summaries (M10.5) are built by pure functions in `app/summaries.py` that take numbers +
   a language and return text via `t()`, so they are unit-testable without Streamlit.
5. Tests (`tests/test_i18n.py`):
   - all three locale files have exactly the same keys and the same `{placeholders}` per key
   - no empty values
   - a static check that `app/**/*.py` contains no hard-coded user-facing string literals passed to common
     Streamlit calls (`st.title/header/subheader/markdown/caption/button/selectbox/...`) except allow-listed
     cases (document the allow-list)
   - summary functions produce text in each language for typical and edge inputs
   - AppTest: the demo flow runs without exceptions in **each** language, and a known translated title appears.

## M12: Translations

1. Write `ja.yaml` and `id.yaml` from `en.yaml`.
   - Japanese: polite, concise research register (です/ます in explanations, noun phrases for labels).
     Indonesian: formal but friendly ("Anda"), standard EYD spelling.
   - Keep these in Latin script / untranslated: SHAP, AUROC, PCA, LODO, k-means, ARI, Cramér's V, taxon names,
     file names, numbers. Use established terms where they exist (e.g. JA: 腸内細菌叢, 主成分分析, 交差検証,
     信頼区間, 相対存在量; ID: mikrobioma usus, analisis komponen utama (PCA), validasi silang, selang
     kepercayaan, kelimpahan relatif).
   - Add `app/locales/GLOSSARY.md`: a 3-column term table (EN | JA | ID) used for consistency.
2. Mark every translated file header with: `# Machine-drafted translation. Needs review by a native speaker.`
3. Layout must survive longer strings (Indonesian is ~20–30% longer than English; Japanese needs no
   spaces for wrapping): no truncated buttons or overlapping labels at a 1280 px wide window.

## M13: Docs and report

- README "Web app" section: language selector, the guided flow, and a note that JA/ID translations are
  machine-drafted and welcome corrections.
- `MORNING_REPORT.md`: add a section for this run with status per milestone, how to try it in each language,
  and **"Sofyan must verify"**: Japanese wording (ask a native speaker), Indonesian wording, the AUROC wording
  bands, and every place where a summary sentence could be read as a causal or clinical claim.

## Acceptance

```bash
uv pip install -e ".[dev,app]"
ruff check src tests scripts app
pytest -q
python scripts/check_public_safety.py
streamlit run app/streamlit_app.py   # Home → "Try an example" → Run → Local → Subgroups, in EN, JA and ID
```

All earlier tests still pass unchanged. No new dependencies. Nothing pushed.
