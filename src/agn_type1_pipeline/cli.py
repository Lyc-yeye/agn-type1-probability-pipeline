from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import InferenceConfig, run_pipeline


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the two-stage P_Type1 -> P_NLS1 spectral classifier."
    )
    parser.add_argument("--input-csv", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--type1-model-dir",
        type=Path,
        default=REPOSITORY_ROOT / "weights" / "type1_detector",
    )
    parser.add_argument(
        "--subtype-model-dir",
        type=Path,
        default=REPOSITORY_ROOT / "weights" / "nls1_bls1",
    )
    parser.add_argument("--type1-threshold", type=float, default=0.80)
    parser.add_argument("--type1-low-threshold", type=float, default=0.30)
    parser.add_argument("--nls1-threshold", type=float, default=0.80)
    parser.add_argument("--bls1-threshold", type=float, default=0.20)
    parser.add_argument("--min-mask-fraction", type=float, default=0.50)
    parser.add_argument("--min-core-fraction", type=float, default=0.98)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--device", choices=["cpu", "cuda"], default=None)
    parser.add_argument(
        "--allow-qc-fail-routing",
        action="store_true",
        help="Allow QC-failed spectra to receive catalog routes.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = InferenceConfig(
        type1_threshold=args.type1_threshold,
        type1_low_threshold=args.type1_low_threshold,
        nls1_threshold=args.nls1_threshold,
        bls1_threshold=args.bls1_threshold,
        min_mask_fraction=args.min_mask_fraction,
        min_core_fraction=args.min_core_fraction,
        batch_size=args.batch_size,
        require_qc=not args.allow_qc_fail_routing,
    )
    summary = run_pipeline(
        input_catalog=args.input_csv,
        output_dir=args.output_dir,
        type1_model_dir=args.type1_model_dir,
        subtype_model_dir=args.subtype_model_dir,
        config=config,
        device_name=args.device,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
