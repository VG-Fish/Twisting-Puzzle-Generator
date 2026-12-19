"""The shared picture, and the twist as something PyTorch can send gradients through."""
from functools import lru_cache

import numpy as np
import torch
from torch import nn

from core import twist as reference


@lru_cache(maxsize=8)
def _order(height, width, rows, cols, back, device):
    """Where each pixel of the twisted picture comes from, worked out by core/twist.py itself."""
    index = np.arange(height * width).reshape(height, width, 1)
    return torch.from_numpy(reference.twist(index, rows, cols, back).ravel()).to(device)


def twist(img, rows, cols, back=False):
    """N x C x H x W picture -> the picture after the twist."""
    h, w = img.shape[-2:]
    return img.flatten(2)[:, :, _order(h, w, rows, cols, back, str(img.device))].view_as(img)


class Canvas(nn.Module):
    """A small network that turns pixel positions into colours. Optimising it instead of raw
    pixels keeps the picture smooth and free of speckle."""

    def __init__(self, height, width, seed, features=128, hidden=256, detail=10.0):
        super().__init__()
        self.height, self.width = height, width
        rng = torch.Generator().manual_seed(seed)
        longest = max(height, width)
        y, x = torch.meshgrid(torch.arange(height) / longest, torch.arange(width) / longest, indexing="ij")
        waves = torch.randn(2, features, generator=rng) * detail
        angle = 2 * torch.pi * torch.stack([x, y], -1).view(-1, 2) @ waves
        self.register_buffer("position", torch.cat([angle.sin(), angle.cos()], -1), persistent=False)
        # Without this each layer squashes the detail, and the picture starts and stays flat grey.
        def even_out():
            return nn.BatchNorm1d(hidden, track_running_stats=False)

        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(seed)
            self.net = nn.Sequential(
                nn.Linear(2 * features, hidden), even_out(), nn.GELU(),
                nn.Linear(hidden, hidden), even_out(), nn.GELU(),
                nn.Linear(hidden, hidden), even_out(), nn.GELU(),
                nn.Linear(hidden, 3), nn.Sigmoid())

    def forward(self):
        return self.net(self.position).T.reshape(1, 3, self.height, self.width)
