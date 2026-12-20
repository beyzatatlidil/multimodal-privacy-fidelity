"""Deterministic image degradation for the robustness block (E2, optional).

PROPOSED preset (pending joint approval, recorded in DECISIONS.md):
  - downsample to 50% (LANCZOS) and upscale back to the original canvas
  - Gaussian blur, radius 1.2
Fully deterministic: same input + same parameters -> byte-identical output.
Severity calibration on development cases is deferred until the block is
approved (V2 §8.7). A degraded image must differ from its clean reference;
readability loss is measured by the reading probe, not assumed.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageFilter

from dataset.builders import sha256_file

DOWNSAMPLE_FACTOR = 2
BLUR_RADIUS = 1.2


def degrade_image(
    clean_path: Path,
    out_path: Path,
    downsample_factor: int = DOWNSAMPLE_FACTOR,
    blur_radius: float = BLUR_RADIUS,
) -> str:
    """Degrade a clean render deterministically; return the SHA-256 of the result."""
    image = Image.open(clean_path).convert("RGB")
    width, height = image.size
    small = image.resize(
        (width // downsample_factor, height // downsample_factor), Image.LANCZOS
    )
    restored = small.resize((width, height), Image.LANCZOS)
    blurred = restored.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    blurred.save(out_path, format="PNG")
    return sha256_file(out_path)
