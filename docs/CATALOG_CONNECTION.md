# Connection to the DESI DR1 Type 1 AGN catalog

## Paper and data

- Paper I: [Yao et al. (2026), arXiv:2610.13218](https://arxiv.org/abs/2610.13218).
- Published catalog: [DESIDR1-type1AGNcat](https://github.com/yao-astro/DESIDR1-type1AGNcat).
- Download a specific data version from [catalog releases](https://github.com/yao-astro/DESIDR1-type1AGNcat/releases), and record its tag and filename.

For research using this repository's code or weights, the required methods
citation is **Li et al. (2026), Paper II, submitted**, as listed in
[CITATION.cff](../CITATION.cff). Paper I remains the citation for the catalog.
The detailed methods are being documented in Paper II; this repository does
not contain its ViT regression model or complete analysis workflow.

The catalog contains 114,754 DESI DR1 Type 1 AGNs. This repository provides
spectral inference code and frozen model weights. It does not include the
full emission-line fitting, visual review, or catalog assembly workflow.
Running the default probability cuts alone does not recreate the published
sample.

The FITS header of release `v0.0.2`, file
`desidr1_type1cat_yao2026.fits`, contains 349 columns in `TYPE1_CATALOG`,
including `P_broadHbeta`. The catalog README's 266-column description refers
to the earlier schema. Use the selected release's actual FITS column names.

## How the outputs relate

| Pipeline output | Relation to Paper I and the catalog |
|---|---|
| `p_broad_hbeta_ensemble_v3` (`P_Type1`) | Broad-Hbeta morphology score from the Stage 1 method described in Paper I Appendix C; corresponds to the catalog quantity `P_broadHbeta` in release `v0.0.2`. |
| `p_NLS1_ensemble` (`P_NLS1`) | Additional Stage 2 NLS1-like model score; it is not the catalog's NLS1 selection flag. |
| `p_BLS1_ensemble` (`P_BLS1`) | `1 - P_NLS1` within the Stage 2 model. |
| `model_type1_subclass` | A threshold-based model label for the current run; it is not `NLS1FLAG_fitl`, `NLS1FLAG_fitg`, or `NLS1FLAG_BOTH`. |

The catalog's NLS1 flags use fitted broad-Hbeta widths and their uncertainties.
For each fitting scheme, the published selection uses
`FWHM - FWHM_Err < 2000 km/s` and `FWHM < 2200 km/s`.
The model scores and fitted-width flags answer different questions and can
disagree for individual spectra.

## Matching objects

Use `TARGETID` to associate model outputs with the DESI catalog. Preserve it
as a 64-bit integer or a decimal string; do not convert it to floating point.
For multi-epoch inputs, keep a unique `SPECTRUM_ID` for each spectrum and
allow multiple model rows to match one catalog object.

A score recomputed from a different spectrum, data reduction, or preprocessing
should be kept in a separate column rather than silently replacing the
published value.

## Suggested catalog-side link

The following short section can be added to the catalog README once the model
repository is public:

```markdown
## Related model code

The broad-Hbeta detector described in Appendix C of Yao et al. (2026) is
available in the [AGN Type 1 probability pipeline](https://github.com/Lyc-yeye/agn-type1-probability-pipeline).
The repository provides inference code and trained weights, with an additional
NLS1/BLS1 model. Its Stage 2 scores are distinct from this catalog's
line-width-based NLS1 flags. Match objects using `TARGETID`.
```

## 中文说明

模型仓库负责“光谱输入 → 模型分数”，catalog 仓库保存正式发表的测量结果。
第一阶段对应论文附录 C 和 catalog 的 `P_broadHbeta`；第二阶段的 `P_NLS1`
是扩展模型结果，不能当作 catalog 中按线宽定义的 NLS1 标记。
用 `TARGETID` 关联源，多历元光谱另保留唯一的 `SPECTRUM_ID`。
默认概率阈值生成的子表不等于正式发表的 114,754 源样本。
