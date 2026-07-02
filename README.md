# Two-Stage Type 1 AGN Probability Pipeline

[Chinese README](README_zh-CN.md) | [Input/output schema](docs/INPUT_OUTPUT.md) | [Model card](MODEL_CARD.md)

This repository is the current inference-only release for a two-stage optical
spectral model. It includes the trained weights and the code needed to run
them. The private training catalogs and full training scripts are not included
in this first public package.

This staged release follows the paper plan for the AGN-Type series. The model
belongs to the second AGN-Type paper, and the training code is planned for a
later release after the associated paper is published.

In plain terms, the pipeline answers two questions:

1. Does this rest-frame optical spectrum look like a broad-Hbeta / Type 1 AGN?
2. If it is a high-confidence Type 1 spectrum, does it look more NLS1-like or
   BLS1-like?

The model is meant to help build catalogs and review samples. It is not a full
AGN taxonomy classifier, and a low Type 1 probability should not be read as an
automatic Type 2 classification.

## What The Pipeline Produces

For each input spectrum, the main output table contains:

| output | meaning |
|---|---|
| `P_Type1` | probability that the spectrum has broad-Hbeta / Type 1-like morphology |
| `P_NLS1` | NLS1-like probability, evaluated inside the Type 1 branch |
| `P_BLS1` | `1 - P_NLS1` |
| `model_route` | Type 1, ambiguous review, non-Type1-like/fail, QC review, or input failed |
| `model_type1_subclass` | model NLS1, model BLS1, boundary/review, or not in Type 1 catalog |

The full column names in the CSV are:

- `p_broad_hbeta_ensemble_v3` for `P_Type1`
- `p_NLS1_ensemble` for `P_NLS1`
- `p_BLS1_ensemble` for `P_BLS1`

The command also writes smaller ready-to-use tables, such as
`type1_catalog.csv`, `model_nls1_catalog.csv`, `model_bls1_catalog.csv`, and
review tables.

## Model Logic

```mermaid
flowchart LR
    A["Rest-frame spectrum"] --> B["4500-5400 Angstrom window"]
    B --> C["Normalized flux + coverage mask"]
    C --> D["Stage 1: Type 1 ensemble"]
    D --> E["P_Type1"]
    E --> F["Type 1 catalog"]
    E --> G["Ambiguous Type 1 review"]
    E --> H["Non-Type1-like / fail review"]
    F --> I["Stage 2: NLS1/BLS1 ensemble"]
    I --> J["P_NLS1"]
    J --> K["MODEL_NLS1"]
    J --> L["MODEL_BLS1"]
    J --> M["MODEL_BOUNDARY"]
```

`MODEL_BOUNDARY` is a probability transition/review region. It is not claimed
as a separate physical AGN class.

## Default Thresholds

The default thresholds are conservative starting points:

| decision | default rule |
|---|---|
| Type 1 catalog | `P_Type1 >= 0.80` |
| ambiguous Type 1 review | `0.30 <= P_Type1 < 0.80` |
| non-Type1-like/fail review | `P_Type1 < 0.30` |
| model NLS1 | `P_NLS1 >= 0.80` inside Type 1 |
| model BLS1 | `P_NLS1 <= 0.20` inside Type 1 |
| Boundary review | `0.20 < P_NLS1 < 0.80` inside Type 1 |

These values are not fixed physical boundaries. They can be adjusted for a new
survey, different spectral quality, different signal-to-noise distribution, or
an externally validated sample. When publishing results, always report the
thresholds you used.

The default values are also recorded in `configs/default_thresholds.json`.

## Installation

Python 3.10 or newer is recommended.

```bash
git clone https://github.com/Lyc-yeye/agn-type1-probability-pipeline.git
cd agn-type1-probability-pipeline
python -m venv .venv
```

Windows:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e .
```

Linux/macOS:

```bash
source .venv/bin/activate
pip install -e .
```

If you need a specific CUDA version of PyTorch, install PyTorch following the
official PyTorch instructions first, then run `pip install -e .`.

## Input Requirements

The input is a CSV table. At minimum it needs:

```csv
TARGETID,SPECTRUM_ID,spec_path
39632929776731688,39632929776731688_desi,spectra/39632929776731688.txt
```

Column meanings:

| column | required | meaning |
|---|---:|---|
| `TARGETID` | yes | object/source identifier |
| `spec_path` | yes | path to the spectrum text file |
| `SPECTRUM_ID` | no | unique spectrum or epoch identifier; if omitted, `TARGETID` is used |

Notes:

- `TARGETID` may repeat if the same object has multiple epochs.
- `SPECTRUM_ID` must be unique.
- `spec_path` can be an absolute path or a path relative to the input CSV.
- Extra columns are allowed and will be kept in `two_stage_scores.csv`.

Each spectrum file should be a whitespace-delimited text file:

```text
rest_wavelength_Angstrom  flux
```

Only the first two columns are used. Extra columns are ignored.

Important preprocessing expectation:

- wavelengths should already be in the rest frame;
- the model uses the 4500-5400 Angstrom region;
- the spectrum should cover the Hbeta/[O III] region well enough for QC;
- Galactic extinction correction, if desired, should be done before running
  this pipeline.

## Quick Demo

The repository includes a tiny synthetic demo. These spectra are only for
checking that the software runs; they are not scientific validation data.

```bash
python examples/make_demo_spectra.py
agn-type1-infer --input-csv examples/input_catalog.csv --output-dir outputs/demo
```

Equivalent direct command:

```bash
python run_inference.py --input-csv examples/input_catalog.csv --output-dir outputs/demo
```

The script `examples/make_demo_spectra.py` creates two simulated text spectra
under `examples/generated_spectra/`. That generated folder is ignored by Git.

## Recommended Use

### One Spectrum

Create a one-row CSV:

```csv
TARGETID,SPECTRUM_ID,spec_path
my_object,my_object_epoch1,spectra/my_object.txt
```

Then run:

```bash
agn-type1-infer --input-csv my_one_spectrum.csv --output-dir outputs/my_object
```

### Many Spectra

Put all spectra in one input CSV:

```csv
TARGETID,SPECTRUM_ID,spec_path
obj001,obj001_epoch1,spectra/obj001.txt
obj002,obj002_epoch1,spectra/obj002.txt
obj003,obj003_epoch1,spectra/obj003.txt
```

Then run:

```bash
agn-type1-infer --input-csv my_catalog.csv --output-dir outputs/my_catalog_run
```

### Use GPU Or CPU

By default, the code uses CUDA if PyTorch can see a GPU. You can also choose
explicitly:

```bash
agn-type1-infer --input-csv my_catalog.csv --output-dir outputs/gpu_run --device cuda
```

```bash
agn-type1-infer --input-csv my_catalog.csv --output-dir outputs/cpu_run --device cpu
```

### Adjust Thresholds

For a stricter Type 1 catalog:

```bash
agn-type1-infer \
  --input-csv my_catalog.csv \
  --output-dir outputs/strict_type1 \
  --type1-threshold 0.90
```

For a more inclusive Type 1 review sample:

```bash
agn-type1-infer \
  --input-csv my_catalog.csv \
  --output-dir outputs/inclusive_review \
  --type1-low-threshold 0.20 \
  --type1-threshold 0.70
```

For stricter NLS1/BLS1 subtype catalogs:

```bash
agn-type1-infer \
  --input-csv my_catalog.csv \
  --output-dir outputs/strict_subtypes \
  --nls1-threshold 0.90 \
  --bls1-threshold 0.10
```

### QC Behavior

By default, spectra that fail model-side QC are routed to `QC_REVIEW` instead
of being placed directly into a catalog. If you want the code to assign routes
even for QC-failed spectra, use:

```bash
agn-type1-infer \
  --input-csv my_catalog.csv \
  --output-dir outputs/allow_qc_fail \
  --allow-qc-fail-routing
```

Use this option carefully, and report it if the results are used in a paper or
catalog.

## Output Files

The main output is:

```text
two_stage_scores.csv
```

It contains one row per input spectrum and keeps the input order.

The command also writes:

| file | content |
|---|---|
| `type1_catalog.csv` | high-confidence Type 1 rows |
| `model_nls1_catalog.csv` | high-confidence model NLS1 rows |
| `model_bls1_catalog.csv` | high-confidence model BLS1 rows |
| `model_boundary_review.csv` | Type 1 rows in the NLS1/BLS1 middle region |
| `ambiguous_type1_review.csv` | intermediate `P_Type1` rows |
| `non_type1_or_fail_review.csv` | low `P_Type1` rows; not automatically Type 2 |
| `qc_review.csv` | spectra that failed model-side QC |
| `input_failed.csv` | spectra that could not be prepared |
| `run_summary.json` | run settings, thresholds, device, paths, and row counts |

See [docs/INPUT_OUTPUT.md](docs/INPUT_OUTPUT.md) for the full column list.

## Model Scope

The model uses only the rest-frame 4500-5400 Angstrom region. It does not use
the full spectrum.

Internal held-out benchmarks:

| task | ROC AUC | average precision |
|---|---:|---:|
| broad-Hbeta / Type 1 | 0.9912 | 0.9974 |
| NLS1 vs BLS1 inside Type 1 | 0.9948 | 0.9852 |

These values describe the internal development/test distribution. Users should
check calibration and completeness for new surveys, resolutions, redshift
ranges, and signal-to-noise regimes.

## Repository Layout

```text
.
|-- README.md
|-- README_zh-CN.md
|-- MODEL_CARD.md
|-- configs/default_thresholds.json
|-- docs/INPUT_OUTPUT.md
|-- examples/
|-- src/agn_type1_pipeline/
|-- weights/
|-- run_inference.py
|-- pyproject.toml
`-- requirements.txt
```

## Citation

This model is associated with the second paper in the AGN-Type series. Please
cite that paper after its bibliographic information is available. For
pre-publication use, cite the repository version or release tag and state the
adopted probability thresholds.

The current repository is the inference package. The training code is planned
for a later release after the associated paper is published.

## License

A license has not yet been selected. Add a `LICENSE` file before making the
repository public; until then, no reuse license is granted.
