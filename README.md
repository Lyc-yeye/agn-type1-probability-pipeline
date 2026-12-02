# Type 1 AGN Spectral Classifier

[中文](README_zh-CN.md) · [Input/output fields](docs/INPUT_OUTPUT.md) · [Model card](MODEL_CARD.md)

This repository provides inference code and pretrained weights for a two-stage spectral classifier. The first stage identifies broad-Hβ / Type 1 AGN spectra. The second assigns NLS1/BLS1 scores to spectra that pass the Type 1 selection.

The models use the rest-frame 4500–5400 Å region. The flux is normalized and interpolated onto a 1024-point grid, with a second channel recording wavelength coverage. Each stage averages the predictions of three independently trained models.

This version contains classification inference. Training scripts and the ViT parameter regression model are not included.

## Papers and catalog

The methods paper is **Li et al. (2026), Paper II, submitted**. Detailed methods will be presented there. Citation metadata are provided in [CITATION.cff](CITATION.cff).

The broad-Hβ classification method is briefly described in Appendix C of [Paper I (Yao et al. 2026)](https://arxiv.org/abs/2610.13218). The published measurements are available in the [DESI DR1 Type 1 AGN catalog](https://github.com/yao-astro/DESIDR1-type1AGNcat). The Stage 1 score corresponds to its `P_broadHbeta` field. Match sources using `TARGETID`.

Keep Stage 2 NLS1/BLS1 scores separate from the catalog's `NLS1FLAG` fields, which are based on fitted line widths. Samples selected with the default model thresholds also differ from the final paper catalog. See [catalog connection](docs/CATALOG_CONNECTION.md) for details.

## Installation

Python 3.10 or later and Git LFS are required. A separate Python environment is recommended.

```bash
git lfs install
git clone https://github.com/Lyc-yeye/agn-type1-probability-pipeline.git
cd agn-type1-probability-pipeline
git lfs pull
python -m pip install -e .
```

The weights are stored with Git LFS. If a `.pt` file is only about a hundred bytes, the actual weights have not been downloaded. Check the output of `git lfs pull`.

## Input

Prepare a CSV table, for example `input.csv`:

```csv
TARGETID,SPECTRUM_ID,spec_path
obj001,obj001_epoch1,spectra/obj001_epoch1.txt
obj001,obj001_epoch2,spectra/obj001_epoch2.txt
```

| Field | Description |
|---|---|
| `TARGETID` | Source identifier; required |
| `spec_path` | Spectrum file path; required. Relative paths are resolved from the directory containing the CSV. |
| `SPECTRUM_ID` | Unique spectrum identifier; defaults to `TARGETID` if omitted |

Multi-epoch spectra may share a `TARGETID`, but each must have a unique `SPECTRUM_ID`. Other input columns are retained in the output table.

Each spectrum must be a whitespace-delimited numeric text file. The first two columns are rest-frame wavelength in Å and flux. Any header must start with `#`. Error columns and other extra columns are currently ignored. Apply the redshift and Galactic extinction corrections before preparing the input files.

## Run

```bash
agn-type1-infer --input-csv input.csv --output-dir outputs/run1
```

You can also use `python run_inference.py` with the same arguments. The program uses CUDA when available. Add `--device cpu` to run on the CPU.

To check the installation with the included synthetic spectra:

```bash
python examples/make_demo_spectra.py
agn-type1-infer --input-csv examples/input_catalog.csv --output-dir outputs/demo
```

These spectra check that the software runs; they are not model validation data.

## Scores and thresholds

| Short name | Output field | Meaning |
|---|---|---|
| `P_Type1` | `p_broad_hbeta_ensemble_v3` | Broad-Hβ / Type 1 morphology score |
| `P_NLS1` | `p_NLS1_ensemble` | Stage 2 NLS1 score |
| `P_BLS1` | `p_BLS1_ensemble` | `1 - P_NLS1` |

The default selection rules are:

| Condition | Assignment |
|---|---|
| `P_Type1 >= 0.80` | Type 1 sample |
| `0.30 <= P_Type1 < 0.80` | Retain for review |
| `P_Type1 < 0.30` | Low-score sample |
| Within Type 1, `P_NLS1 >= 0.80` | `MODEL_NLS1` |
| Within Type 1, `P_NLS1 <= 0.20` | `MODEL_BLS1` |
| Within Type 1, `0.20 < P_NLS1 < 0.80` | `MODEL_BOUNDARY`; retain for review |

By default, these rules apply only to spectra that pass quality checks. Failed checks lead to `QC_REVIEW`. Stage 2 runs only on spectra that pass quality checks and meet the Type 1 threshold; `P_NLS1` is left blank for other rows.

A low `P_Type1` does not directly identify a Type 2 AGN, and `MODEL_BOUNDARY` does not define a new physical class. The scores are used for spectral selection. Thresholds can be adjusted for the sample. For example, to raise the Type 1 threshold to 0.90:

```bash
agn-type1-infer --input-csv input.csv --output-dir outputs/strict --type1-threshold 0.90
```

See `agn-type1-infer --help` for other options.

## Output

| File | Content |
|---|---|
| `two_stage_scores.csv` | Scores, quality checks, and classification labels for all input spectra |
| `type1_catalog.csv` | Selected Type 1 spectra |
| `model_nls1_catalog.csv` | `MODEL_NLS1` spectra |
| `model_bls1_catalog.csv` | `MODEL_BLS1` spectra |
| `*_review.csv` | Intermediate-score, low-score, or QC-failed spectra |
| `input_failed.csv` | Spectra that could not be read or preprocessed |
| `run_summary.json` | Run settings, device, and sample counts |

The main table preserves the input order, with one row per input spectrum. See [field definitions](docs/INPUT_OUTPUT.md) for the full schema.

## Test results

| Task | ROC AUC | Average precision |
|---|---:|---:|
| Broad-Hβ / Type 1 classification | 0.9912 | 0.9974 |
| NLS1/BLS1 classification | 0.9948 | 0.9852 |

These values come from internal test sets. Evaluate performance separately when applying the models to other surveys or different spectral quality ranges.

## License and citation

The code and model weights are for non-commercial scientific research only, under the terms in [LICENSE](LICENSE). Papers, reports, and other research outputs using the models must cite **Li et al. (2026), Paper II, submitted**, and report the repository version or commit and the adopted thresholds. [CITATION.cff](CITATION.cff) will be updated when a public preprint or publication becomes available.

If you use the published DESI catalog, also cite [Yao et al. (2026), Paper I](https://arxiv.org/abs/2610.13218). Commercial use requires separate written permission. Third-party dependencies and the catalog retain their own terms.
