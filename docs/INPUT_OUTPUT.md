# Input and output contract

## Input catalog

Required columns:

| column | type | description |
|---|---|---|
| `TARGETID` | string | source identifier |
| `spec_path` | string | spectrum text path |

Optional standard column:

| column | type | description |
|---|---|---|
| `SPECTRUM_ID` | string | unique observation identifier; defaults to `TARGETID` |

Other user columns are preserved in `two_stage_scores.csv`.

Relative `spec_path` values are resolved relative to the directory containing
the input CSV. `SPECTRUM_ID` must be unique, while `TARGETID` may repeat for
multi-epoch spectra.

## Spectrum file

Whitespace-delimited text:

| position | required | description |
|---|---:|---|
| column 1 | yes | rest-frame wavelength in Angstrom |
| column 2 | yes | flux or consistently scaled flux density |
| column 3+ | no | ignored by the current release |

The preprocessing code:

1. removes non-finite samples;
2. sorts and deduplicates wavelength;
3. robustly normalizes the flux;
4. interpolates onto 1024 points from 4500 to 5400 Angstrom;
5. fills uncovered pixels with zero;
6. records real coverage in a second mask channel.

The model tensor is `(N, 2, 1024)`:

```text
channel 0 = robust-normalized flux
channel 1 = real wavelength coverage mask
```

## Main output

`two_stage_scores.csv` preserves input order through `input_row`.

### Identity and status

| column | description |
|---|---|
| `input_row` | zero-based row number in the input catalog |
| `TARGETID` | input source identifier |
| `SPECTRUM_ID` | unique spectrum identifier |
| `spec_path` | resolved absolute spectrum path |
| `dataset_status` | `ok_mask` or `failed` |
| `dataset_fail_reason` | preprocessing error for failed inputs |

### Quality control

| column | description |
|---|---|
| `qc_good` | whether the spectrum passes model-side QC |
| `qc_reason` | `good` or semicolon-separated reasons |
| `mask_valid_frac` | covered fraction of the full model grid |
| `mask_core_frac_4650_5150` | covered fraction of the central region |
| `qc_p01`, `qc_p99` | normalized-flux percentiles |
| `qc_robust_std` | robust normalized-flux scatter |
| `qc_max_absdiff` | largest adjacent-pixel change |
| `qc_spike_frac` | fraction of large adjacent-pixel changes |
| `qc_hbeta_local_std` | robust scatter around Hbeta |

### Stage 1

| column | description |
|---|---|
| `p_broad_hbeta_ensemble_v3` | `P_Type1` ensemble mean |
| `p_broad_hbeta_ensemble_std_v3` | ensemble standard deviation |
| `p_type1_model_seed_*` | individual ensemble-member scores |

### Stage 2

Stage 2 is evaluated only for QC-accepted spectra satisfying the adopted Type 1
catalog threshold.

| column | description |
|---|---|
| `p_NLS1_ensemble` | `P_NLS1` ensemble mean |
| `p_BLS1_ensemble` | `1 - P_NLS1` |
| `p_NLS1_std` | ensemble standard deviation |
| `subtype_margin` | `abs(P_NLS1 - P_BLS1)` |
| `model_subtype_confidence` | maximum subtype probability |
| `p_nls1_model_seed_*` | individual ensemble-member scores |

### Routes

Allowed `model_route` values:

| value | meaning |
|---|---|
| `TYPE1_CATALOG` | high-confidence broad-Hbeta morphology |
| `AMBIGUOUS_TYPE1_CANDIDATE` | intermediate-probability review pool |
| `NON_TYPE1_OR_FAIL` | low broad-Hbeta probability; not automatically Type 2 |
| `QC_REVIEW` | preprocessing succeeded but QC failed |
| `INPUT_FAILED` | spectrum could not be prepared |

Allowed `model_type1_subclass` values:

| value | meaning |
|---|---|
| `MODEL_NLS1` | high-confidence NLS1-like Type 1 |
| `MODEL_BLS1` | high-confidence BLS1-like Type 1 |
| `MODEL_BOUNDARY` | subtype probability transition/review region |
| `NOT_IN_TYPE1_CATALOG` | Stage 2 not used for catalog assignment |

## Product files

| file | content |
|---|---|
| `two_stage_scores.csv` | complete row-level output |
| `type1_catalog.csv` | all `TYPE1_CATALOG` rows |
| `model_nls1_catalog.csv` | high-confidence model NLS1 rows |
| `model_bls1_catalog.csv` | high-confidence model BLS1 rows |
| `model_boundary_review.csv` | subtype transition/review rows |
| `ambiguous_type1_review.csv` | intermediate `P_Type1` rows |
| `non_type1_or_fail_review.csv` | low `P_Type1` rows |
| `qc_review.csv` | QC-failed rows |
| `input_failed.csv` | unreadable or unusable inputs |
| `run_summary.json` | paths, thresholds, device, and counts |
