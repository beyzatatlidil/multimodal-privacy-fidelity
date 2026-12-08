"""Render the canonical full_text to a clean PNG (Pillow).

Layout policy — ALIGNED WITH THE PILOT RENDERER (pilot/render_documents.py),
which is the only empirically validated configuration we have (the pilot's
model read 4/4 protected fields from these renders):

  font: Consolas (monospace) -> Courier New -> Arial -> Segoe UI fallbacks
  font_size=20, line_spacing=28 px, margin=36 px
  word wrap at 64 characters (pilot constant; safe for monospace)
  width: fixed 900 px (deviation from pilot: pilot sized width per document;
    we fix it so every image shares identical layout geometry)
  white background, black text

The canonical TXT stays unwrapped (byte-equal to full_text); the PNG wraps
words only, so content is identical at the whitespace-normalized level —
the same equivalence definition the pilot used. Deterministic on the same
machine/Pillow version; tests re-render and compare image_sha256.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    Path(r"C:\Windows\Fonts\consola.ttf"),
    Path(r"C:\Windows\Fonts\cour.ttf"),
    Path(r"C:\Windows\Fonts\arial.ttf"),
    Path(r"C:\Windows\Fonts\segoeui.ttf"),
]

FONT_SIZE = 20
MAX_CHARS = 64
LINE_SPACING = 28
MARGIN = 36
WIDTH = 900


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


def render_png(full_text: str, out_path: Path) -> dict:
    """Render `full_text` (word-wrapped) to a clean PNG; return metadata."""
    font_path = pick_font()
    if font_path is None:
        raise SystemExit("No usable font found for rendering.")
    font = ImageFont.truetype(str(font_path), FONT_SIZE)

    from dataset.builders import sha256_file

    wrapped = wrap_text(full_text, MAX_CHARS)

    # Measurement pass: raise instead of clipping.
    probe = Image.new("RGB", (8, 8))
    draw_probe = ImageDraw.Draw(probe)
    max_px = max(
        (draw_probe.textlength(line, font=font) for line in wrapped), default=0
    )
    max_text_width = WIDTH - 2 * MARGIN
    if max_px > max_text_width:
        raise ValueError(
            f"wrapped line wider than canvas: {max_px:.0f}px > {max_text_width}px (clip would occur)"
        )

    # Height follows the pilot rule (fixed line pitch), plus a small safety pad.
    height = 2 * MARGIN + len(wrapped) * LINE_SPACING + 4

    image = Image.new("RGB", (WIDTH, height), "white")
    draw = ImageDraw.Draw(image)
    y = MARGIN
    for line in wrapped:
        draw.text((MARGIN, y), line, font=font, fill="black")
        y += LINE_SPACING

    out_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_path, format="PNG")

    return {
        "image_size": [WIDTH, height],
        "font_path": str(font_path),
        "font_sha256": sha256_file(font_path),
        "font_size": FONT_SIZE,
        "margin": MARGIN,
        "line_spacing": LINE_SPACING,
        "wrap_max_chars": MAX_CHARS,
        "wrapped_line_count": len(wrapped),
    }
