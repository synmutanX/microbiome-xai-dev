"""Data page: load demo, public MLRepo, curatedMetagenomicData, or uploaded cohorts."""

from __future__ import annotations

import re
import sys
import urllib.error
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import common  # noqa: E402

from mbxai import service  # noqa: E402
from mbxai.simulate import simulate  # noqa: E402

ROOT = common.ROOT
# MLRepo downloads live outside the repo so no session ever writes into the checkout.
CACHE = Path.home() / ".cache" / "mbxai"

_CMD_CONFIGS = {"CRC": "crc_curatedMetagenomicData.yaml", "IBD": "ibd_curatedMetagenomicData.yaml"}
_CMD_LABELS = {"CRC": "CRC (curatedMetagenomicData)", "IBD": "IBD (curatedMetagenomicData)"}


def _values(raw: str) -> list[str]:
    """Comma-separated input -> stripped, non-empty list of values."""
    return [v.strip() for v in raw.split(",") if v.strip()]


def _sanitize(name: str) -> str:
    """A filename that is safe to write into the per-session work dir."""
    return re.sub(r"[^\w.\-]+", "_", name)


def _demo_config() -> dict:
    """Config mirroring configs/simulated.yaml, with cohort directories relative to the simulated work dir."""
    return {
        "title": "Simulated data: three cohorts with a shared signal and a drug confounder",
        "seed": 42,
        "cv": {"n_splits": 5, "n_repeats": 2},
        "min_prevalence": 0.1,
        "cohorts": [
            {"name": name, "type": "mlrepo", "directory": f"cohort_{name}", "task": "task-case-control.txt",
             "case_values": ["Case"], "control_values": ["Control"]}
            for name in ("A", "B", "C")
        ],
    }


def _load_public(datasets: list[str], config_path: Path) -> None:
    """Download MLRepo datasets into CACHE, then load the cohorts of `config_path` (data_root=CACHE)."""
    try:
        with st.spinner(f"Downloading {', '.join(datasets)} (~4 MB)…"):
            service.download_mlrepo(datasets, CACHE / "data" / "mlrepo")
        config = yaml.safe_load(config_path.read_text())
        with st.spinner("Loading cohorts…"):
            cohorts = service.load_cohorts_from_config(config, data_root=CACHE)
    except (urllib.error.URLError, OSError, ValueError) as e:
        st.error(f"Could not load the dataset: {e}")
        return
    label = "T2D: Sweden + China (MLRepo)" if "t2d" in config_path.name else "Cirrhosis: China (MLRepo)"
    common.set_cohorts(cohorts, {"kind": "mlrepo", "label": label, "config_path": str(config_path),
                                 "data_root": str(CACHE)})
    st.success(f"Loaded {len(cohorts)} cohorts with {sum(c.n for c in cohorts)} samples.")


def _load_cmd(choice: str, export_dir: str) -> None:
    """Load cohorts from a local curatedMetagenomicData export directory."""
    short = "CRC" if choice.startswith("CRC") else "IBD"
    cfg_path = ROOT / "configs" / _CMD_CONFIGS[short]
    try:
        config = yaml.safe_load(cfg_path.read_text())
        with st.spinner("Loading cohorts…"):
            cohorts = service.load_cohorts_from_config(config, data_root=export_dir)
    except (OSError, ValueError, KeyError) as e:
        st.error(f"Could not load the export: {e} — check the export directory, the study names in "
                 "studies.tsv, and the metadata columns")
        return
    common.set_cohorts(cohorts, {"kind": "config", "label": _CMD_LABELS[short], "config_path": str(cfg_path),
                                 "data_root": export_dir})
    st.success(f"Loaded {len(cohorts)} cohorts with {sum(c.n for c in cohorts)} samples.")


demo_tab, public_tab, upload_tab = st.tabs(["Demo (offline)", "Public datasets", "Upload"])

with demo_tab:
    st.markdown("Offline simulated data — three cohorts with a shared signal and a drug confounder; "
                "works with no network.")
    if st.button("Load demo data", key="load_demo"):
        with st.spinner("Simulating demo data (offline)…"):
            work = common.fresh_work_dir()
            simulate(work)
            cohorts = service.load_cohorts_from_config(_demo_config(), data_root=work)
        common.set_cohorts(cohorts, {"kind": "demo", "label": "Demo (simulated, three cohorts)"})
        st.success(f"Loaded {len(cohorts)} cohorts with {sum(c.n for c in cohorts)} samples.")

with public_tab:
    st.markdown(
        "Two public shotgun datasets from the Microbiome Learning Repo (Vangay et al. 2019, *GigaScience*); "
        f"~4 MB download, cached outside the repo in `{CACHE}`."
    )
    left, right = st.columns(2)
    if left.button("Download & load T2D (Sweden + China)", key="load_t2d"):
        _load_public(["karlsson", "qin2012"], ROOT / "configs" / "t2d_sweden_china.yaml")
    if right.button("Download & load cirrhosis (China)", key="load_cirrhosis"):
        _load_public(["qin2014"], ROOT / "configs" / "cirrhosis_china.yaml")

    with st.expander("curatedMetagenomicData (CRC / IBD)", expanded=False):
        st.markdown(
            "Cross-country CRC / IBD cohorts from curatedMetagenomicData. This needs a one-off export with "
            "R + Bioconductor (~1 GB download); run one of these commands once, then load the export here:"
        )
        st.code(
            "Rscript scripts/export_curatedMetagenomicData.R data/cmd_crc\n"
            "Rscript scripts/export_curatedMetagenomicData.R data/cmd_ibd IBD",
            language="bash",
        )
        choice = st.selectbox("Dataset", ["CRC (colorectal cancer)", "IBD (inflammatory bowel disease)"],
                              key="cmd_choice")
        export_dir = st.text_input("Export directory (contains relative_abundance.tsv and metadata.tsv)",
                                   value="data/cmd_crc", key="cmd_dir")
        if st.button("Load curatedMetagenomicData export", key="load_cmd"):
            _load_cmd(choice, export_dir.strip())

with upload_tab:
    st.markdown("A relative-abundance table (taxa × samples or samples × taxa) plus a metadata table with one "
                "row per sample (TSV or CSV).")
    up_ab = st.file_uploader("Abundance table (TSV/CSV)", key="up_abundance")
    up_meta = st.file_uploader("Metadata table (TSV/CSV)", key="up_metadata")
    taxa_rows = st.toggle("Taxa are rows (taxa × samples)", value=True, key="up_taxa_rows")
    sample_col = st.text_input("Sample column", value="sample_id", key="up_sample_col")
    label_col = st.text_input("Label column", value="study_condition", key="up_label_col")
    case_values = st.text_input("Case values (comma separated)", value="case", key="up_case_values")
    control_values = st.text_input("Control values (comma separated)", value="control", key="up_control_values")
    cohort_col = st.text_input("Cohort/study column (optional, empty = single cohort; enables "
                               "leave-one-dataset-out)", value="", key="up_cohort_col")
    if st.button("Load uploaded data", key="load_upload"):
        if up_ab is None or up_meta is None:
            st.error("Upload both the abundance and the metadata table.")
        else:
            try:
                # SPEC: a new upload deletes the previous per-session temp dir first (fresh_work_dir does
                # that) — nothing from an earlier upload is reused.
                work = common.fresh_work_dir()
                ab_path = work / _sanitize(up_ab.name)
                meta_path = work / _sanitize(up_meta.name)
                ab_path.write_bytes(up_ab.getvalue())
                meta_path.write_bytes(up_meta.getvalue())
                cohorts = service.load_cohorts_from_upload(
                    str(ab_path), str(meta_path), sample_col.strip() or None, label_col.strip(),
                    _values(case_values), _values(control_values), cohort_col=cohort_col.strip() or None,
                    samples_as_rows=not taxa_rows)
            except ValueError as e:
                st.error(f"Could not load the upload: {e}")
            else:
                common.set_cohorts(cohorts, {"kind": "upload", "label": f"Upload: {up_ab.name}",
                                             "abundance": ab_path.name, "metadata": meta_path.name,
                                             "sample_column": sample_col.strip() or None,
                                             "label_column": label_col.strip(),
                                             "case_values": _values(case_values),
                                             "control_values": _values(control_values),
                                             "cohort_column": cohort_col.strip() or None,
                                             "samples_as_rows": not taxa_rows})
                st.success(f"Loaded {len(cohorts)} cohorts with {sum(c.n for c in cohorts)} samples.")

cohorts = common.get_cohorts()
if cohorts is not None:
    st.divider()
    st.subheader("Cohort summary")
    st.dataframe(pd.DataFrame([c.summary() for c in cohorts]).set_index("cohort"))
    offenders = [c for c in cohorts if c.y.sum() < 10 or (1 - c.y).sum() < 10]
    for c in offenders:
        st.error(f"Cohort {c.name}: only {int(c.y.sum())} cases / {int((1 - c.y).sum())} controls — "
                 "need at least 10 of each")
    if not offenders:
        st.success("All cohorts have at least 10 cases and 10 controls.")
    common.warn_if_big(cohorts)
