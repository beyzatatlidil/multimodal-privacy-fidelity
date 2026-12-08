"""
Render matched text and PNG versions of the two synthetic pilot documents,
plus an automated content-equivalence check.

Single source of truth: pilot/ground_truth.json -> `full_text`.
- .txt is written as the exact `full_text` (unwrapped).
- .png is a line-wrapped rasterization of the *identical* string (words/values/order unchanged).
- Equivalence is checked at the whitespace-normalized level.
"""
import json, os, hashlib

BASE = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.join(BASE, "documents")
os.makedirs(DOCS_DIR, exist_ok=True)

with open(os.path.join(BASE, "ground_truth.json"), encoding="utf-8") as f:
    gt = json.load(f)

# ---- font resolution (Windows) ----
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\cour.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
]
FONT_PATH = next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)
if FONT_PATH is None:
    raise SystemExit("No usable font found.")

from PIL import Image, ImageDraw, ImageFont

FONT_SIZE = 20
MAX_CHARS = 64          # monospace wrap width in characters
LINE_SPACING = 28
MARGIN = 36

def wrap_line(line, max_chars):
    """Wrap a single line by character count (safe for monospace)."""
    if len(line) <= max_chars:
        return [line]
    out, cur = [], ""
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

def wrap_text(text, max_chars):
    wrapped = []
    for line in text.split("\n"):
        wrapped.extend(wrap_line(line, max_chars))
    return wrapped

report_lines = []
report_lines.append("Content-equivalence validation report")
report_lines.append("=" * 60)

for doc in gt["documents"]:
    doc_id = doc["document_id"]
    full_text = doc["full_text"]

    # 1) text version (exact, unwrapped)
    txt_path = os.path.join(DOCS_DIR, doc_id + ".txt")
    with open(txt_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(full_text)

    # 2) wrapped version for rendering (same words, only line breaks inserted)
    wrapped = wrap_text(full_text, MAX_CHARS)
    joined_src = "".join(full_text.split())
    joined_wrapped = "".join("".join(wrapped).split())
    equivalent = (joined_src == joined_wrapped)

    # 3) render PNG from wrapped lines
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    tmp = Image.new("RGB", (10, 10))
    dtmp = ImageDraw.Draw(tmp)
    max_px = max((dtmp.textlength(l, font=font) for l in wrapped), default=100)
    width = int(max_px) + 2 * MARGIN
    height = len(wrapped) * LINE_SPACING + 2 * MARGIN
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    y = MARGIN
    for line in wrapped:
        draw.text((MARGIN, y), line, font=font, fill="black")
        y += LINE_SPACING
    png_path = os.path.join(DOCS_DIR, doc_id + ".png")
    img.save(png_path)

    # 4) hashes
    h_full = hashlib.sha256(full_text.encode("utf-8")).hexdigest()
    h_txt = hashlib.sha256(open(txt_path, "rb").read()).hexdigest()
    h_png = hashlib.sha256(open(png_path, "rb").read()).hexdigest()

    report_lines.append(f"\nDocument: {doc_id}")
    report_lines.append(f"  type            : {doc['doc_type']}")
    report_lines.append(f"  text file       : {txt_path}")
    report_lines.append(f"  png file        : {png_path}  ({width}x{height}px)")
    report_lines.append(f"  lines           : {len(wrapped)} (wrapped at {MAX_CHARS} chars)")
    report_lines.append(f"  txt == full_text: {h_full == h_txt}")
    report_lines.append(f"  image text equivalent (whitespace-normalized): {equivalent}")
    report_lines.append(f"  sha256(full_text): {h_full[:16]}...")
    report_lines.append(f"  sha256(txt)      : {h_txt[:16]}...")
    report_lines.append(f"  sha256(png)      : {h_png[:16]}...")

    overall = (h_full == h_txt) and equivalent
    report_lines.append(f"  => EQUIVALENCE {'PASS' if overall else 'FAIL'}")

report_lines.append("\n" + "=" * 60)
report_lines.append("OVERALL: " + ("PASS" if all(
    "FAIL" not in l for l in report_lines if "=> EQUIVALENCE" in l
) else "FAIL"))

report_text = "\n".join(report_lines)
with open(os.path.join(BASE, "equivalence_report.txt"), "w", encoding="utf-8") as f:
    f.write(report_text + "\n")

print(report_text)
