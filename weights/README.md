# Released Model Weights

This directory contains the frozen checkpoints used by the inference-only
pipeline. There are two model stages:

- `type1_detector`: estimates the broad-Hbeta / Type 1-like probability
  `P_Type1`.
- `nls1_bls1`: estimates the NLS1-like probability `P_NLS1` within the
  high-confidence Type 1 branch.

Each stage contains three checkpoint files because the public prediction uses a
three-member ensemble. The three models were trained with different random
seeds but the same architecture and input definition. During inference, the
pipeline runs all three checkpoints and averages their probabilities; the
scatter among the three predictions is also reported as an uncertainty/review
diagnostic.

Expected layout:

```text
weights/
  type1_detector/
    model_config.json
    model_seed_42/model_best.pt
    model_seed_1042/model_best.pt
    model_seed_2042/model_best.pt
  nls1_bls1/
    model_config.json
    model_seed_42/model_best.pt
    model_seed_1042/model_best.pt
    model_seed_2042/model_best.pt
```

Each checkpoint contains a frozen `model_state_dict`. The inference code does
not require the training catalogs or original labels.

The checkpoint files are binary model artifacts. For public hosting, Git LFS or
tagged GitHub Release assets are recommended so repository clones remain small.
