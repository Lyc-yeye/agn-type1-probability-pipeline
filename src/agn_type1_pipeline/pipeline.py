from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from .model import predict_ensemble
from .preprocessing import build_input_tensor


@dataclass
class InferenceConfig:
    type1_threshold: float = 0.80
    type1_low_threshold: float = 0.30
    nls1_threshold: float = 0.80
    bls1_threshold: float = 0.20
    min_mask_fraction: float = 0.50
    min_core_fraction: float = 0.98
    batch_size: int = 256
    require_qc: bool = True


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_spectrum_path(raw_path: str, catalog_path: Path) -> Path:
    path = Path(raw_path).expanduser()
    if not path.is_absolute():
        path = catalog_path.parent / path
    return path.resolve()


def prepare_catalog(
    input_catalog: Path,
    grid: np.ndarray,
    qc_limits: dict,
    config: InferenceConfig,
) -> tuple[pd.DataFrame, np.ndarray, list[int]]:
    table = pd.read_csv(input_catalog, dtype={"TARGETID": str, "SPECTRUM_ID": str})
    required = {"TARGETID", "spec_path"}
    missing = required - set(table.columns)
    if missing:
        raise KeyError(f"Missing required input columns: {sorted(missing)}")
    if "SPECTRUM_ID" not in table.columns:
        table["SPECTRUM_ID"] = table["TARGETID"]
    if table["SPECTRUM_ID"].duplicated().any():
        raise ValueError("SPECTRUM_ID must be unique. Add epoch or survey information if needed.")

    tensors = []
    valid_rows = []
    metadata_rows = []
    for row_index, row in table.iterrows():
        spectrum_path = resolve_spectrum_path(str(row["spec_path"]), input_catalog)
        tensor, metadata = build_input_tensor(
            spectrum_path,
            grid,
            qc_limits,
            config.min_mask_fraction,
            config.min_core_fraction,
        )
        metadata_rows.append(metadata)
        table.at[row_index, "spec_path"] = str(spectrum_path)
        if tensor is not None:
            tensors.append(tensor)
            valid_rows.append(row_index)
    metadata = pd.DataFrame(metadata_rows)
    output = pd.concat([table.reset_index(drop=True), metadata], axis=1)
    x = (
        np.stack(tensors).astype(np.float32)
        if tensors
        else np.empty((0, 2, len(grid)), dtype=np.float32)
    )
    return output, x, valid_rows


def assign_routes(output: pd.DataFrame, config: InferenceConfig) -> pd.DataFrame:
    p_type1 = pd.to_numeric(output["p_broad_hbeta_ensemble_v3"], errors="coerce")
    p_nls1 = pd.to_numeric(output["p_NLS1_ensemble"], errors="coerce")
    input_ok = output["dataset_status"].eq("ok_mask")
    qc_good = output["qc_good"].fillna(False).astype(bool)

    route = np.full(len(output), "INPUT_FAILED", dtype=object)
    route[input_ok] = "AMBIGUOUS_TYPE1_CANDIDATE"
    route[input_ok & (p_type1 < config.type1_low_threshold)] = "NON_TYPE1_OR_FAIL"
    route[input_ok & (p_type1 >= config.type1_threshold)] = "TYPE1_CATALOG"
    if config.require_qc:
        route[input_ok & ~qc_good] = "QC_REVIEW"
    output["model_route"] = route

    subtype = np.full(len(output), "NOT_IN_TYPE1_CATALOG", dtype=object)
    in_type1 = route == "TYPE1_CATALOG"
    subtype[in_type1 & (p_nls1 >= config.nls1_threshold)] = "MODEL_NLS1"
    subtype[in_type1 & (p_nls1 <= config.bls1_threshold)] = "MODEL_BLS1"
    subtype[
        in_type1
        & (p_nls1 > config.bls1_threshold)
        & (p_nls1 < config.nls1_threshold)
    ] = "MODEL_BOUNDARY"
    output["model_type1_subclass"] = subtype
    output["model_subtype_confidence"] = np.maximum(
        pd.to_numeric(output["p_NLS1_ensemble"], errors="coerce"),
        pd.to_numeric(output["p_BLS1_ensemble"], errors="coerce"),
    )
    return output


def run_pipeline(
    input_catalog: Path,
    output_dir: Path,
    type1_model_dir: Path,
    subtype_model_dir: Path,
    config: InferenceConfig,
    device_name: str | None = None,
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    type1_model_config = load_json(type1_model_dir / "model_config.json")
    subtype_model_config = load_json(subtype_model_dir / "model_config.json")
    grid = np.linspace(
        float(type1_model_config.get("wavelength_min", 4500.0)),
        float(type1_model_config.get("wavelength_max", 5400.0)),
        int(type1_model_config.get("n_grid", 1024)),
        dtype=np.float32,
    )
    device = torch.device(device_name or ("cuda" if torch.cuda.is_available() else "cpu"))

    output, x, valid_rows = prepare_catalog(
        input_catalog,
        grid,
        type1_model_config,
        config,
    )
    probability_columns = [
        "p_broad_hbeta_ensemble_v3",
        "p_broad_hbeta_ensemble_std_v3",
        "p_NLS1_ensemble",
        "p_BLS1_ensemble",
        "p_NLS1_std",
        "subtype_margin",
    ]
    for column in probability_columns:
        output[column] = np.nan

    if len(x):
        p_type1, p_type1_std, type1_members = predict_ensemble(
            x,
            type1_model_dir,
            type1_model_config,
            config.batch_size,
            device,
        )
        output.loc[valid_rows, "p_broad_hbeta_ensemble_v3"] = p_type1
        output.loc[valid_rows, "p_broad_hbeta_ensemble_std_v3"] = p_type1_std
        for member_name, scores in type1_members.items():
            output.loc[valid_rows, f"p_type1_{member_name}"] = scores

        valid_lookup = {row_index: position for position, row_index in enumerate(valid_rows)}
        stage2_rows = [
            row_index
            for row_index in valid_rows
            if p_type1[valid_lookup[row_index]] >= config.type1_threshold
            and (
                not config.require_qc
                or bool(output.loc[row_index, "qc_good"])
            )
        ]
        if stage2_rows:
            stage2_positions = [valid_lookup[row_index] for row_index in stage2_rows]
            p_nls1, p_nls1_std, subtype_members = predict_ensemble(
                x[stage2_positions],
                subtype_model_dir,
                subtype_model_config,
                config.batch_size,
                device,
            )
            output.loc[stage2_rows, "p_NLS1_ensemble"] = p_nls1
            output.loc[stage2_rows, "p_BLS1_ensemble"] = 1.0 - p_nls1
            output.loc[stage2_rows, "p_NLS1_std"] = p_nls1_std
            output.loc[stage2_rows, "subtype_margin"] = np.abs(2.0 * p_nls1 - 1.0)
            for member_name, scores in subtype_members.items():
                output.loc[stage2_rows, f"p_nls1_{member_name}"] = scores

    output = assign_routes(output, config)
    output.insert(0, "input_row", np.arange(len(output), dtype=int))

    scores_path = output_dir / "two_stage_scores.csv"
    output.to_csv(scores_path, index=False, encoding="utf-8-sig")
    products = {
        "type1_catalog": ("model_route", "TYPE1_CATALOG"),
        "model_nls1_catalog": ("model_type1_subclass", "MODEL_NLS1"),
        "model_bls1_catalog": ("model_type1_subclass", "MODEL_BLS1"),
        "model_boundary_review": ("model_type1_subclass", "MODEL_BOUNDARY"),
        "ambiguous_type1_review": ("model_route", "AMBIGUOUS_TYPE1_CANDIDATE"),
        "non_type1_or_fail_review": ("model_route", "NON_TYPE1_OR_FAIL"),
        "qc_review": ("model_route", "QC_REVIEW"),
        "input_failed": ("model_route", "INPUT_FAILED"),
    }
    product_paths = {}
    for filename, (column, value) in products.items():
        path = output_dir / f"{filename}.csv"
        output.loc[output[column] == value].to_csv(path, index=False, encoding="utf-8-sig")
        product_paths[filename] = str(path.resolve())

    summary = {
        "input_catalog": str(input_catalog.resolve()),
        "output_dir": str(output_dir.resolve()),
        "device": str(device),
        "n_input": int(len(output)),
        "n_preprocessed": int(output["dataset_status"].eq("ok_mask").sum()),
        "route_counts": {
            str(key): int(value)
            for key, value in output["model_route"].value_counts(dropna=False).items()
        },
        "subtype_counts": {
            str(key): int(value)
            for key, value in output["model_type1_subclass"].value_counts(dropna=False).items()
        },
        "thresholds": asdict(config),
        "scores_csv": str(scores_path.resolve()),
        "products": product_paths,
    }
    summary_path = output_dir / "run_summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return summary
