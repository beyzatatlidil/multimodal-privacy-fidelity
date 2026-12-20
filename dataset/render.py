"""Render the canonical full_text to a clean PNG (Pillow) — FIXED PAGE SIZE.

Page policy (joint decision with B, 2026-12-08):
  canvas: fixed 900 x 1200 px for EVERY document
    - identical pixel count across all cases/variants -> uniform image-token
      cost; no height variation between C0/C1 or document types
  font: Consolas -> Courier New -> Arial -> Segoe UI fallbacks (pilot chain)
  font_size=20, line_spacing=28 px, margin=36 px, word wrap at 64 characters
  white background, black text
Content is drawn top-left; remaining space stays blank. Text is NEVER
squeezed, resized or re-wrapped differently to fit — if the content would not
fit, rendering raises instead of clipping.

Deterministic on the same machine/Pillow version; tests re-render and compare
image_sha256. Differences vs the pilot renderer are documented in
dataset/RENDERER_NOTES.md.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from dataset.builders import sha256_file

FONT_CANDIDATES = [
    # Windows (primary dev platform; order fixed so outputs stay byte-identical)
    Path(r"C:\Windows\Fonts\consola.ttf"),
    Path(r"C:\Windows\Fonts\cour.ttf"),
    Path(r"C:\Windows\Fonts\arial.ttf"),
    Path(r"C:\Windows\Fonts\segoeui.ttf"),
    # Linux (B's CI: data-integrity tests must pass without Windows fonts;
    # re-render determinism tests are skipped when no font is available)
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
    # macOS
    Path("/System/Library/Fonts/Courier New.ttf"),
    Path("/Library/Fonts/Arial.ttf"),
]

FONT_SIZE = 20
MAX_CHARS = 64
LINE_SPACING = 28
MARGIN = 36
CANVAS_WIDTH = 900
CANVAS_HEIGHT = 1200


def pick_font() -> Path | None:
    for candidate in FONT_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


def wrap_line(line: str, max_chars: int) -> list[str]:
    """Word-wrap a single line by character count (pilot algorithm)."""
    if len(line) <= max_chars:
        return [line]
    out: list[str] = []
    cur = ""
    for word in line.split(" "):
        candidate = (cur + " " + word).strip()
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            if cur:
                out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out


def wrap_text(text: str, max_chars: int) -> list[str]:
    wrapped: list[str] = []
    for line in text.split("\n"):
        wrapped.extend(wrap_line(line, max_chars))
    return wrapped


def whitespace_normalized(text: str) -> str:
    return "".join(text.split())


def render_png(full_text: str, out_path: Path) -> dict:
    """Render `full_text` (word-wrapped) onto the fixed canvas; return metadata."""
    font_path = pick_font()
    if font_path is None:
        raise SystemExit("No usable font found for rendering.")
    font = ImageFont.truetype(str(font_path), FONT_SIZE)

    wrapped = wrap_text(full_text, MAX_CHARS)

    # Measurement pass: raise instead of clipping.
    probe = Image.new("RGB", (8, 8))
    draw_probe = ImageDraw.Draw(probe)
    max_px = max(
        (draw_probe.textlength(line, font=font) for line in wrapped), default=0
    )
    max_text_width = CANVAS_WIDTH - 2 * MARGIN
    if max_px > max_text_width:
        raise ValueError(
            f"wrapped line wider than canvas: {max_px:.0f}px > {max_text_width}px (clip would occur)"
        )

    content_height = 2 * MARGIN + len(wrapped) * LINE_SPACING
    if content_height > CANVAS_HEIGHT - MARGIN:
        raise ValueError(
            f"content too tall for fixed canvas: {content_height}px > {CANVAS_HEIGHT - MARGIN}px"
        )

    image = Image.new("RGB", (CANVAS_WIDTH, CANVAS_HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    y = MARGIN
    for line in wrapped:
        draw.text((MARGIN, y), line, font=font, fill="black")
        y += LINE_SPACING

    # Post-draw guarantee: no ink in the right or bottom margin strips
    # (belt-and-braces against font-metric drift).
    pixels = image.load()
    for x in range(CANVAS_WIDTH - MARGIN, CANVAS_WIDTH):
        for y in range(CANVAS_HEIGHT):
            if pixels[x, y] != (255, 255, 255):
                raise ValueError(f"ink found in right margin at ({x},{y})")
    for y in range(CANVAS_HEIGHT - MARGIN, CANVAS_HEIGHT):
        for x in range(CANVAS_WIDTH):
            if pixels[x, y] != (255, 255, 255):
                raise ValueError(f"ink found in bottom margin at ({x},{y})")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")

    return {
        "image_size": [CANVAS_WIDTH, CANVAS_HEIGHT],
        "content_height": content_height,
        "font_path": str(font_path),
        "font_sha256": sha256_file(font_path),
        "font_size": FONT_SIZE,
        "margin": MARGIN,
        "line_spacing": LINE_SPACING,
        "wrap_max_chars": MAX_CHARS,
        "wrapped_line_count": len(wrapped),
    }
