# Model Card

This file explains what the released models are meant to do, what they should
not be used for, and what information should be reported when using them.

This is an inference-only release. The trained weights and the code needed to
run them are included, but the private training catalogs and full training
scripts are not included in this first public version.

Stage 1 is the broad-Hbeta detector described in Appendix C of
[Yao et al. (2026), Paper I](https://arxiv.org/abs/2610.13218).
The [associated DESI DR1 catalog](https://github.com/yao-astro/DESIDR1-type1AGNcat)
contains the published spectral measurements. Stage 2 is an additional
NLS1/BLS1 model; its scores do not replace the catalog's line-width-based
NLS1 flags. See [catalog connection](docs/CATALOG_CONNECTION.md).

Research use is limited to non-commercial scientific research under
[LICENSE](LICENSE), with citation of the submitted Paper II methods manuscript
as specified in [CITATION.cff](CITATION.cff). This classification package does
not include the ViT regression model discussed in that manuscript.

## What The Models Do

The pipeline has two steps.

| step | output | plain-language meaning |
|---|---|---|
| Stage 1 | `P_Type1` | how likely the spectrum looks like a broad-Hbeta / Type 1 AGN |
| Stage 2 | `P_NLS1` | for high-confidence Type 1 spectra, how NLS1-like it looks compared with BLS1 |

Both stages use the rest-frame 4500-5400 Angstrom part of the spectrum. The
input is normalized, interpolated onto a fixed 1024-pixel grid, and paired with
a mask channel that records which wavelength pixels are actually covered by the
data.

Each stage is a three-model ensemble. The final probability is the average of
three checkpoints trained with different random seeds. The scatter among the
three predictions is also written out, because disagreement between models is a
useful warning sign for review.

## How The Labels Were Used

Stage 1 was trained using reliable broad-Hbeta Type 1 examples and reliable
non-Type1 examples.

Stage 2 was trained using high-confidence NLS1 and BLS1 examples inside the
Type 1 sample.

Boundary objects were not treated as a clean third training class in the binary
NLS1/BLS1 model. Instead, they are handled after inference as a middle
probability region that should be reviewed more carefully.

The original fitting labels are not needed when running the released inference
code.

## Internal Test Performance

These numbers describe internal held-out tests from the development sample.
They should not be read as guaranteed performance on every new survey or every
new data reduction.

| task | ROC AUC | average precision | best-F1 threshold |
|---|---:|---:|---:|
| broad-Hbeta / Type 1 | 0.9912 | 0.9974 | 0.30 |
| NLS1 vs BLS1 | 0.9948 | 0.9852 | 0.58 |

The public catalog thresholds are deliberately more conservative than the
best-F1 thresholds:

- Type 1 catalog: `P_Type1 >= 0.80`
- model NLS1: `P_NLS1 >= 0.80`
- model BLS1: `P_NLS1 <= 0.20`
- middle values are treated as review or boundary regions

These thresholds are recommended starting points. For a new survey, different
signal-to-noise distribution, or different preprocessing, users should check
calibration and may adjust the thresholds.

## Good Uses

This model is suitable for:

- building a homogeneous broad-Hbeta Type 1 candidate catalog;
- finding broad-Hbeta objects that may have been missed by a fitting pipeline;
- selecting high-purity NLS1-like and BLS1-like candidates;
- creating boundary or uncertain samples for visual review;
- prioritizing spectra for refitting or follow-up checks;
- searching for multi-epoch spectral-state candidates, with later validation.

## Things This Model Should Not Be Used For

This model should not be used as:

- a full AGN taxonomy classifier;
- a direct Seyfert 2, LINER, composite, or star-forming classifier;
- proof of a changing-look AGN from one spectrum alone;
- a replacement for emission-line fitting;
- a replacement for FWHM, luminosity, or black-hole mass measurements;
- a calibrated probability model on a new survey without validation.

A low `P_Type1` only means the spectrum is not broad-Hbeta / Type 1-like
according to this model. It does not automatically mean the object is Type 2.

## Main Limitations

- The reported performance comes from the internal held-out sample.
- The probabilities may shift for different surveys, resolutions, redshift
  ranges, signal-to-noise levels, or preprocessing choices.
- Low-S/N spectra and incomplete Hbeta/[O III] coverage can give unstable
  scores.
- The training anchors inherit the selection effects and systematics of the
  original fitting/labeling process.
- `P_NLS1` should be interpreted as a model similarity score, not as a full
  physical classification by itself.

## What To Report When Using The Model

When using this model in a paper, note, or catalog release, please report:

1. the repository version, release tag, or commit;
2. the thresholds used for `P_Type1` and `P_NLS1`;
3. whether QC gating was enabled;
4. the survey and spectral preprocessing steps;
5. any visual inspection, refitting, or external validation that was done.
