# Renderer notes — pilot vs main-study renderer (Researcher A)

Joint decision with Researcher B, 2026-12-08: fixed page size for every image.

| Aspect | Pilot (`pilot/render_documents.py`) | Main study (`dataset/render.py`) |
|---|---|---|
| Canvas | dynamic width (max line + margins, ~776 px); dynamic height | **fixed 900 × 1200 px for every document** |
| Rationale | compact per-document image | uniform pixel count → uniform image-token cost; no height/pixel-count variation between C0/C1 or document types (B's feedback, item 1) |
| Font chain | Consolas → Courier New → Arial → Segoe UI | identical chain |
| Font size | 20 px | 20 px (never resized to fit) |
| Word wrap | 64 chars | 64 chars (same algorithm) |
| Line spacing / margin | 28 px / 36 px | 28 px / 36 px |
| Colors | white bg, black text | white bg, black text |
| Fit policy | content sized to text | fixed canvas; content drawn top-left, remaining space blank; render **raises** if content would not fit (no squeezing, no clipping) |
| Checks | whitespace-normalized equivalence, hashes | + right/bottom margin pixel scans, width pre-check, height pre-check, deterministic re-render hash tests |

Recorded per image in `dataset/render_manifest.json`: width, height, content
height, file size (bytes), character count, wrapped line count, font path +
SHA-256, wrap width, whitespace-equivalence flag, source and image SHA-256.
The fixed canvas means images are byte-identical in dimensions but differ in
content; `image_sha256` still identifies each document uniquely.

Blank space is intentional: it is the cost of a uniform page size and must not
be interpreted as content difference. The reading probe is the empirical
readability check (development gate: ≥95% all-four success per model).
