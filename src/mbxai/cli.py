"""Command-line interface: `mbxai run`, `mbxai local`, `mbxai fetch-mlrepo`, `mbxai simulate`."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import warnings
from pathlib import Path

import pandas as pd
import yaml

from . import __version__

# Microbiome Learning Repo (Vangay et al. 2019, GigaScience; MIT licence), pinned commit
MLREPO_COMMIT = "4bbfee98c911d861c40664e93fa1dee28bb415da"
MLREPO_RAW = f"https://raw.githubusercontent.com/knights-lab/MLRepo/{MLREPO_COMMIT}/datasets"
MLREPO_FILES = {
    "karlsson": ["taxatable.txt", "mapping-orig.txt", "task-normal-diabetes.txt"],
    "qin2012": ["taxatable.txt", "mapping-orig.txt", "task-healthy-diabetes.txt"],
    "qin2014": ["taxatable.txt", "mapping-orig.txt", "task-healthy-cirrhosis.txt"],
}


def cmd_run(a):
    from .analysis import run

    config = yaml.safe_load(Path(a.config).read_text())
    summary = run(config, a.out, a.data_root)
    print(json.dumps({"report": str(Path(a.out) / "report.html"),
                      "within_cohort_auc": {m: {k: round(v["auc_oof"], 3) for k, v in r["within_cohort"].items()}
                                            for m, r in summary["models"].items()}}, indent=2))


def cmd_fetch(a):
    from .service import download_mlrepo

    try:
        out = download_mlrepo(a.datasets, a.out)
    except ValueError as err:      # keep the CLI's clean one-line error, as before the refactor
        sys.exit(str(err))
    print(f"MLRepo data (commit {MLREPO_COMMIT[:7]}) in {out}")


def cmd_local(a):
    from . import report as rp
    from . import service
    from .local import waterfall_frame

    config = yaml.safe_load(Path(a.config).read_text())
    model_kw = {"min_prevalence": config.get("min_prevalence", 0.1), "transform": config.get("transform", "log"),
                "n_jobs": config.get("n_jobs", -1)}
    cohorts = service.load_cohorts_from_config(config, a.data_root)
    out = Path(a.out)
    (out / "tables").mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    res = service.run_local(cohorts, model_name=a.model, scheme=a.scheme, k=a.k, top_n=a.top_n,
                            seed=config.get("seed", 42), **model_kw)
    result = res["result"]

    result.shap.to_csv(out / "tables" / "local_shap.tsv", sep="\t")
    pd.DataFrame({"sample": result.shap.index, "cohort": result.cohort.to_numpy(), "fold": result.fold.to_numpy(),
                  "y": result.y.to_numpy(), "prob": result.prob.to_numpy(),
                  "base_value": result.base_value.to_numpy(), "output": result.output.to_numpy()}
                 ).to_csv(out / "tables" / "predictions.tsv", sep="\t", index=False)
    for key, fname in (("abundance_pca", "abundance_pca.tsv"), ("shap_pca", "shap_pca.tsv")):
        z = res[key].scores.copy()
        z["y"] = result.y.reindex(z.index)
        z["prob"] = result.prob.reindex(z.index)
        z["cohort"] = result.cohort.reindex(z.index)
        z.to_csv(out / "tables" / fname, sep="\t")
    pd.DataFrame({"sample": res["clusters"].index, "cluster": res["clusters"].to_numpy()}) \
        .to_csv(out / "tables" / "clusters.tsv", sep="\t", index=False)
    res["cluster_summary"].to_csv(out / "tables" / "cluster_summary.tsv", sep="\t")

    labels = result.y.reindex(res["abundance_pca"].scores.index)
    rp.plot_pca_pair(res["abundance_pca"].scores, res["shap_pca"].scores, labels,
                     out / "figures" / "pca_shap_vs_abundance.png",
                     title=f"{a.model} local explanation", var_abun=tuple(res["abundance_pca"].explained_variance_ratio),
                     var_shap=tuple(res["shap_pca"].explained_variance_ratio), case_label=cohorts[0].case_label,
                     control_label=cohorts[0].control_label)
    # deterministic example: best correctly predicted case, else the overall best case
    mask = (res["correct"] & (result.y == 1)).to_numpy()
    candidates = result.prob.index[mask]
    if not len(candidates):
        candidates = result.prob.index[(result.y == 1).to_numpy()]
    sid = result.prob.loc[candidates].idxmax()
    wf = waterfall_frame(result, sid, top_n=a.top_n)
    rp.plot_waterfall(wf, out / "figures" / "waterfall_example.png", title=f"SHAP waterfall: {sid}")

    summary = {"title": config.get("title", "Local explanations"), "model": a.model, "scheme": res["scheme"],
               "output_space": result.output_space, "n_samples": int(len(result.shap)),
               "cohorts": [c.summary() for c in cohorts], "n_correct": int(res["correct"].sum()), "k": a.k,
               "cluster_stability": res["cluster_stability"],
               "shap_pca_explained_variance_ratio": res["shap_pca"].explained_variance_ratio.tolist(),
               "abundance_pca_explained_variance_ratio": res["abundance_pca"].explained_variance_ratio.tolist(),
               "additivity_max_abs_error": res["additivity_max_abs_error"], "waterfall_sample": sid}
    (out / "local_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({"out": str(out), "scheme": res["scheme"], "output_space": result.output_space,
                      "additivity_max_abs_error": round(res["additivity_max_abs_error"], 6),
                      "n_samples": int(len(result.shap))}, indent=2))


def cmd_simulate(a):
    from .simulate import simulate

    truth = simulate(a.out, seed=a.seed)
    print(json.dumps(truth, indent=2))


def main(argv=None):
    p = argparse.ArgumentParser(prog="mbxai", description="Explainable, cross-cohort microbiome biomarkers")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(required=True)

    r = sub.add_parser("run", help="run an analysis from a YAML config")
    r.add_argument("config")
    r.add_argument("--out", default="results")
    r.add_argument("--data-root", default=".", help="paths in the config are relative to this directory")
    r.set_defaults(func=cmd_run)

    l = sub.add_parser("local", help="held-out SHAP, PCA, case clustering and waterfalls from a YAML config")
    l.add_argument("config")
    l.add_argument("--out", default="results/local")
    l.add_argument("--scheme", choices=["auto", "lodo", "oof"], default="auto",
                   help="auto = lodo with >= 2 cohorts, oof with a single one")
    l.add_argument("--model", choices=["rf", "lasso"], default="rf", help="model used for held-out SHAP")
    l.add_argument("--k", type=int, default=4, help="number of case clusters")
    l.add_argument("--top-n", type=int, default=10, help="taxa per waterfall")
    l.add_argument("--data-root", default=".", help="paths in the config are relative to this directory")
    l.set_defaults(func=cmd_local)

    f = sub.add_parser("fetch-mlrepo", help="download public datasets from the Microbiome Learning Repo")
    f.add_argument("--out", default="data/mlrepo")
    f.add_argument("datasets", nargs="*", default=list(MLREPO_FILES))
    f.set_defaults(func=cmd_fetch)

    s = sub.add_parser("simulate", help="write a small simulated multi-cohort dataset")
    s.add_argument("--out", default="data/simulated")
    s.add_argument("--seed", type=int, default=7)
    s.set_defaults(func=cmd_simulate)

    a = p.parse_args(argv)
    # scikit-learn deprecation notices and saga convergence chatter are not actionable for users
    warnings.filterwarnings("ignore", category=FutureWarning)
    warnings.filterwarnings("ignore", message=".*converge.*")
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(asctime)s %(message)s")
    a.func(a)


if __name__ == "__main__":
    main()
