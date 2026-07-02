from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
import torch.nn as nn


class SEBlock1D(nn.Module):
    def __init__(self, channels: int, reduction: int = 8) -> None:
        super().__init__()
        hidden = max(channels // reduction, 4)
        self.net = nn.Sequential(
            nn.AdaptiveAvgPool1d(1),
            nn.Conv1d(channels, hidden, kernel_size=1),
            nn.GELU(),
            nn.Conv1d(hidden, channels, kernel_size=1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x * self.net(x)


class MultiScaleBlock(nn.Module):
    def __init__(
        self,
        in_channels: int,
        out_channels: int,
        kernel_sizes: tuple[int, ...] = (5, 11, 21, 41),
        dropout: float = 0.22,
    ) -> None:
        super().__init__()
        self.branches = nn.ModuleList(
            [
                nn.Sequential(
                    nn.Conv1d(
                        in_channels,
                        out_channels,
                        kernel_size=kernel_size,
                        padding=kernel_size // 2,
                        bias=False,
                    ),
                    nn.BatchNorm1d(out_channels),
                    nn.GELU(),
                )
                for kernel_size in kernel_sizes
            ]
        )
        self.project = nn.Sequential(
            nn.Conv1d(
                out_channels * len(kernel_sizes),
                out_channels,
                kernel_size=1,
                bias=False,
            ),
            nn.BatchNorm1d(out_channels),
            nn.GELU(),
            SEBlock1D(out_channels),
            nn.Dropout(dropout),
        )
        if in_channels != out_channels:
            self.shortcut = nn.Sequential(
                nn.Conv1d(in_channels, out_channels, kernel_size=1, bias=False),
                nn.BatchNorm1d(out_channels),
            )
        else:
            self.shortcut = nn.Identity()
        self.activation = nn.GELU()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        merged = torch.cat([branch(x) for branch in self.branches], dim=1)
        return self.activation(self.project(merged) + self.shortcut(x))


class PaperMultiScaleResNet1D(nn.Module):
    def __init__(
        self,
        base_channels: int,
        kernel_sizes: tuple[int, ...] = (5, 11, 21, 41),
        dropout: float = 0.22,
        in_channels: int = 2,
    ) -> None:
        super().__init__()
        c = base_channels
        self.stem = nn.Sequential(
            nn.Conv1d(in_channels, c, kernel_size=9, padding=4, bias=False),
            nn.BatchNorm1d(c),
            nn.GELU(),
        )
        self.stage1 = nn.Sequential(
            MultiScaleBlock(c, c, kernel_sizes, dropout),
            MultiScaleBlock(c, c, kernel_sizes, dropout),
            nn.MaxPool1d(2),
        )
        self.stage2 = nn.Sequential(
            MultiScaleBlock(c, 2 * c, kernel_sizes, dropout),
            MultiScaleBlock(2 * c, 2 * c, kernel_sizes, dropout),
            nn.MaxPool1d(2),
        )
        self.stage3 = nn.Sequential(
            MultiScaleBlock(2 * c, 3 * c, kernel_sizes, dropout),
            MultiScaleBlock(3 * c, 3 * c, kernel_sizes, dropout),
            nn.MaxPool1d(2),
        )
        self.stage4 = nn.Sequential(
            MultiScaleBlock(3 * c, 4 * c, kernel_sizes, dropout),
            MultiScaleBlock(4 * c, 4 * c, kernel_sizes, dropout),
        )
        self.head = nn.Sequential(
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(4 * c, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.stem(x)
        x = self.stage1(x)
        x = self.stage2(x)
        x = self.stage3(x)
        x = self.stage4(x)
        return self.head(x).squeeze(1)


def discover_checkpoints(model_dir: Path) -> list[Path]:
    paths = sorted(model_dir.glob("model_seed_*/model_best.pt"))
    if not paths:
        paths = sorted(model_dir.glob("*.pt"))
    if not paths:
        raise FileNotFoundError(f"No model checkpoints found under {model_dir}")
    return paths


def load_model(
    checkpoint: Path,
    model_config: dict,
    device: torch.device,
) -> PaperMultiScaleResNet1D:
    model = PaperMultiScaleResNet1D(
        base_channels=int(model_config["base_channels"]),
        kernel_sizes=tuple(model_config.get("kernel_sizes", [5, 11, 21, 41])),
        dropout=float(model_config.get("dropout", 0.22)),
        in_channels=int(model_config.get("in_channels", 2)),
    ).to(device)
    payload = torch.load(checkpoint, map_location=device, weights_only=False)
    for key in ("model_state_dict", "model_state", "model"):
        if key in payload:
            state_dict = payload[key]
            break
    else:
        state_dict = payload
    model.load_state_dict(state_dict)
    model.eval()
    return model


@torch.inference_mode()
def predict_ensemble(
    x: np.ndarray,
    model_dir: Path,
    model_config: dict,
    batch_size: int,
    device: torch.device,
) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    paths = discover_checkpoints(model_dir)
    member_scores: dict[str, np.ndarray] = {}
    for path in paths:
        model = load_model(path, model_config, device)
        scores = []
        for start in range(0, len(x), batch_size):
            batch = torch.from_numpy(x[start : start + batch_size]).float().to(device)
            scores.append(torch.sigmoid(model(batch)).cpu().numpy().astype(np.float32))
        name = path.parent.name if path.parent != model_dir else path.stem
        member_scores[name] = np.concatenate(scores) if scores else np.empty(0)
        del model
    stacked = np.vstack(list(member_scores.values()))
    return stacked.mean(axis=0), stacked.std(axis=0), member_scores
