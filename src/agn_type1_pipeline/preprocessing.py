from __future__ import annotations

from pathlib import Path

import numpy as np


def robust_std(values: np.ndarray) -> float:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return float("nan")
    median = np.nanmedian(values)
    return float(1.4826 * np.nanmedian(np.abs(values - median)))


def read_spectrum(path: Path) -> tuple[np.ndarray, np.ndarray]:
    array = np.loadtxt(path)
    if array.ndim == 1:
        array = array.reshape(1, -1)
    if array.shape[1] < 2:
        raise ValueError("Spectrum must contain at least wavelength and flux columns")
    return array[:, 0].astype(float), array[:, 1].astype(float)


def prepare_unique_spectrum(
    wavelength: np.ndarray,
    flux: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    valid = np.isfinite(wavelength) & np.isfinite(flux)
    wavelength = np.asarray(wavelength)[valid]
    flux = np.asarray(flux)[valid]
    if wavelength.size < 20:
        raise ValueError("too_few_valid_points")
    order = np.argsort(wavelength)
    wavelength = wavelength[order]
    flux = flux[order]
    wavelength, unique_indices = np.unique(wavelength, return_index=True)
    flux = flux[unique_indices]
    if wavelength.size < 20:
        raise ValueError("too_few_unique_points")
    return wavelength, flux


def robust_normalize(
    wavelength: np.ndarray,
    flux: np.ndarray,
    wavelength_min: float,
    wavelength_max: float,
) -> np.ndarray:
    candidate_windows = [
        (4500.0, 4700.0),
        (5100.0, 5350.0),
        (5200.0, 5400.0),
        (
            wavelength_min,
            min(wavelength_min + 0.18 * (wavelength_max - wavelength_min), wavelength_max),
        ),
        (
            max(wavelength_max - 0.18 * (wavelength_max - wavelength_min), wavelength_min),
            wavelength_max,
        ),
    ]
    continuum = np.zeros_like(wavelength, dtype=bool)
    for lower, upper in candidate_windows:
        continuum |= (wavelength >= lower) & (wavelength <= upper)
    values = flux[continuum & np.isfinite(flux)]
    if values.size < 20:
        values = flux[np.isfinite(flux)]
    if values.size < 20:
        raise ValueError("too_few_points_for_normalization")

    scale = np.nanmedian(values)
    if not np.isfinite(scale) or abs(scale) < 1e-30:
        scale = np.nanpercentile(np.abs(values), 75)
    if not np.isfinite(scale) or abs(scale) < 1e-30:
        scale = 1.0

    normalized = flux / scale
    finite = np.isfinite(normalized)
    if finite.sum() < 20:
        raise ValueError("normalization_produced_too_few_finite_points")
    median = np.nanmedian(normalized[finite])
    mad = np.nanmedian(np.abs(normalized[finite] - median))
    if np.isfinite(mad) and mad > 1e-8:
        lower = median - 8.0 * 1.4826 * mad
        upper = median + 8.0 * 1.4826 * mad
        normalized = np.clip(normalized, lower, upper)
    return normalized.astype(float)


def make_masked_tensor(
    wavelength: np.ndarray,
    normalized_flux: np.ndarray,
    grid: np.ndarray,
) -> np.ndarray:
    mask = ((grid >= wavelength.min()) & (grid <= wavelength.max())).astype(np.float32)
    interpolated = np.interp(grid, wavelength, normalized_flux).astype(np.float32)
    interpolated[mask == 0] = 0.0
    return np.stack([interpolated, mask], axis=0)


def compute_qc(
    tensor: np.ndarray,
    grid: np.ndarray,
    limits: dict,
    min_mask_fraction: float = 0.50,
    min_core_fraction: float = 0.98,
) -> dict:
    flux = tensor[0].astype(float)
    mask = tensor[1].astype(float) > 0.5
    finite = np.isfinite(flux) & mask
    broad_core = (grid >= 4650.0) & (grid <= 5150.0)
    hbeta_core = (
        (grid >= float(limits.get("hbeta_core_min", 4820.0)))
        & (grid <= float(limits.get("hbeta_core_max", 4905.0)))
    )
    mask_fraction = float(mask.mean())
    core_fraction = float(mask[broad_core].mean())
    base = {
        "mask_valid_frac": mask_fraction,
        "mask_core_frac_4650_5150": core_fraction,
    }
    if finite.sum() < 20:
        return {
            **base,
            "qc_good": False,
            "qc_reason": "too_few_finite_real_points",
        }

    values = flux[finite]
    p01, p05, p50, p95, p99 = np.nanpercentile(values, [1, 5, 50, 95, 99])
    absmax = float(np.nanmax(np.abs(values)))
    rstd = robust_std(values)
    differences = np.diff(values)
    max_abs_difference = (
        float(np.nanmax(np.abs(differences))) if differences.size else float("nan")
    )
    difference_std = robust_std(differences)
    if np.isfinite(difference_std) and difference_std > 1e-8:
        spike_threshold = max(8.0 * difference_std, 3.0)
        spike_fraction = float(np.mean(np.abs(differences) > spike_threshold))
    else:
        spike_fraction = 0.0
    hbeta_values = flux[hbeta_core & finite]
    hbeta_std = robust_std(hbeta_values) if hbeta_values.size > 5 else float("nan")

    reasons = []
    if mask_fraction < min_mask_fraction:
        reasons.append("maskfrac_low")
    if core_fraction < min_core_fraction:
        reasons.append("corefrac_low")
    if absmax > float(limits.get("qc_abs_flux_max", 30.0)):
        reasons.append("absmax")
    if p01 < float(limits.get("qc_flux_p01_min", -10.0)):
        reasons.append("p01_low")
    if p99 > float(limits.get("qc_flux_p99_max", 20.0)):
        reasons.append("p99_high")
    if np.isfinite(rstd) and rstd > float(limits.get("qc_robust_std_max", 5.0)):
        reasons.append("rstd_high")
    if np.isfinite(max_abs_difference) and max_abs_difference > float(
        limits.get("qc_spike_absdiff_max", 18.0)
    ):
        reasons.append("maxdiff_high")
    if spike_fraction > float(limits.get("qc_spike_frac_max", 0.02)):
        reasons.append("spikefrac_high")
    if np.isfinite(hbeta_std) and hbeta_std > float(
        limits.get("qc_hbeta_local_std_max", 6.0)
    ):
        reasons.append("hbeta_rstd_high")

    return {
        **base,
        "qc_good": not reasons,
        "qc_reason": "good" if not reasons else ";".join(reasons),
        "qc_p01": float(p01),
        "qc_p05": float(p05),
        "qc_p50": float(p50),
        "qc_p95": float(p95),
        "qc_p99": float(p99),
        "qc_absmax": absmax,
        "qc_robust_std": float(rstd),
        "qc_max_absdiff": max_abs_difference,
        "qc_spike_frac": spike_fraction,
        "qc_hbeta_local_std": float(hbeta_std),
    }


def build_input_tensor(
    path: Path,
    grid: np.ndarray,
    qc_limits: dict,
    min_mask_fraction: float,
    min_core_fraction: float,
) -> tuple[np.ndarray | None, dict]:
    metadata = {
        "dataset_status": "failed",
        "dataset_fail_reason": "",
        "wave_min_raw": np.nan,
        "wave_max_raw": np.nan,
    }
    try:
        wavelength, flux = read_spectrum(path)
        metadata["wave_min_raw"] = float(np.nanmin(wavelength))
        metadata["wave_max_raw"] = float(np.nanmax(wavelength))
        wavelength, flux = prepare_unique_spectrum(wavelength, flux)
        normalized = robust_normalize(wavelength, flux, float(grid.min()), float(grid.max()))
        tensor = make_masked_tensor(wavelength, normalized, grid)
        qc = compute_qc(
            tensor,
            grid,
            qc_limits,
            min_mask_fraction=min_mask_fraction,
            min_core_fraction=min_core_fraction,
        )
        metadata.update(qc)
        metadata["dataset_status"] = "ok_mask"
        return tensor.astype(np.float32), metadata
    except Exception as exc:
        metadata["dataset_fail_reason"] = f"{type(exc).__name__}: {exc}"
        metadata["qc_good"] = False
        metadata["qc_reason"] = "input_failed"
        return None, metadata
