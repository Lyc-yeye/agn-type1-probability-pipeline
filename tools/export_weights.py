"""Export local training checkpoints into the public inference-only layout."""

from __future__ import annotations

import argparse
from pathlib import Path

import torch


def export_ensemble(source: Path, destination: Path) -> None:
    checkpoints = sorted(source.glob("model_seed_*/model_best.pt"))
    if not checkpoints:
        raise FileNotFoundError(f"No checkpoints found under {source}")
    for checkpoint in checkpoints:
        payload = torch.load(checkpoint, map_location="cpu", weights_only=False)
        for key in ("model_state_dict", "model_state", "model"):
            if key in payload:
                state_dict = payload[key]
                break
        else:
            state_dict = payload
        seed_dir = destination / checkpoint.parent.name
        seed_dir.mkdir(parents=True, exist_ok=True)
        torch.save(
            {
                "model_state_dict": state_dict,
                "source_seed": payload.get("seed"),
                "inference_only": True,
            },
            seed_dir / "model_best.pt",
        )
        print(f"Exported {checkpoint} -> {seed_dir / 'model_best.pt'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--type1-source", type=Path, required=True)
    parser.add_argument("--subtype-source", type=Path, required=True)
    parser.add_argument("--weights-dir", type=Path, default=Path("weights"))
    args = parser.parse_args()
    export_ensemble(args.type1_source, args.weights_dir / "type1_detector")
    export_ensemble(args.subtype_source, args.weights_dir / "nls1_bls1")


if __name__ == "__main__":
    main()
