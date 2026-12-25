#!/usr/bin/env python3
"""Lightweight PDF extraction helper for the SeeTrue local Skill (pure PyMuPDF).

Extracts:
  - pages.md              Page-indexed plain text
  - numeric_rows.txt      Spatially sorted text for numeric screening
  - pages/page_XX.png     Readable per-page thumbnails for visual inspection
  - images/               Embedded raster images + images_manifest.json
  - references_raw.txt    Raw References section slice (when detected)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError:
    try:
        import fitz as pymupdf  # type: ignore
    except ImportError:
        sys.stderr.write("ERROR: PyMuPDF is required. Install with: pip install pymupdf\n")
        raise SystemExit(2)


_REF_HEAD_RE = re.compile(r"(?m)^\s*(?:\d+\.?\s+)?(?:References|Bibliography|REFERENCES|BIBLIOGRAPHY)\s*$")
_APP_HEAD_RE = re.compile(r"(?m)^\s*(?:Appendix|APPENDIX|Supplementary|Checklist|NeurIPS Paper Checklist)\b")


def extract_pdf(pdf_path: Path, out_dir: Path, max_thumb_pages: int = 40, dpi: int = 120) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    if any(out_dir.iterdir()):
        raise ValueError("Use a new, empty run directory")
    pages_dir = out_dir / "pages"
    images_dir = out_dir / "images"
    pages_dir.mkdir(exist_ok=True)
    images_dir.mkdir(exist_ok=True)

    doc = pymupdf.open(str(pdf_path))
    num_pages = len(doc)
    md_parts: list[str] = []
    numeric_rows: list[str] = []
    full_pages: list[str] = []
    images_manifest: list[dict] = []
    by_xref = {}
    gaps = []

    scale = dpi / 72.0
    mat = pymupdf.Matrix(scale, scale)

    for idx in range(num_pages):
        pg_num = idx + 1
        page = doc[idx]
        text = page.get_text("text") or ""
        if not text.strip():
            gaps.append([pg_num, "no text layer"])
        full_pages.append(text)
        # Keep reading order for citations, but align separately drawn table cells for screening.
        numeric_rows.append(f"<!-- PAGE {pg_num} -->\n" + page.get_text("text", sort=True))
        md_parts.append(f"\n<!-- PAGE {pg_num} -->\n## Page {pg_num}\n\n{text.strip()}\n")

        if pg_num <= max_thumb_pages:
            thumb_path = pages_dir / f"page_{pg_num:02d}.png"
            page.get_pixmap(matrix=mat, alpha=False).save(str(thumb_path))

        for img_i, info in enumerate(page.get_image_info(xrefs=True), 1):
            xref = info["xref"]
            if not xref:
                gaps.append([pg_num, "inline or unresolved image"])
                continue
            occurrence = {"page": pg_num, "bbox": list(info["bbox"])}
            if xref in by_xref:
                by_xref[xref]["placements"].append(occurrence)
                continue
            try:
                base = doc.extract_image(xref)
                if not base or min(base["width"], base["height"]) < 48:
                    gaps.append([pg_num, f"small or unreadable image {xref}"])
                    continue
                ext = base["ext"].lower()
                if not re.fullmatch("[a-z0-9]+", ext):
                    raise ValueError("invalid extension")
                fname = f"p{pg_num:02d}_img{img_i:02d}_x{xref}.{ext}"
                (images_dir / fname).write_bytes(base["image"])
            except Exception as exc:
                gaps.append([pg_num, f"image {xref} {type(exc).__name__}"])
                continue
            entry = {"file": f"images/{fname}", "page": pg_num, "xref": xref,
                     "width": base["width"], "height": base["height"],
                     "bytes": len(base["image"]), "placements": [occurrence]}
            by_xref[xref] = entry
            images_manifest.append(entry)

    doc.close()

    (out_dir / "pages.md").write_text("\n".join(md_parts), encoding="utf-8")
    (out_dir / "numeric_rows.txt").write_text("\n".join(numeric_rows), encoding="utf-8")
    (out_dir / "images_manifest.json").write_text(
        json.dumps({"pdf": pdf_path.name, "pages": num_pages, "images": images_manifest}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Extract raw References section if present
    joined = "\n".join(full_pages)
    m_ref = _REF_HEAD_RE.search(joined)
    ref_chars = 0
    if m_ref:
        tail = joined[m_ref.end():]
        m_app = _APP_HEAD_RE.search(tail)
        ref_slice = tail[:m_app.start()].strip() if m_app else tail.strip()
        (out_dir / "references_raw.txt").write_text(ref_slice, encoding="utf-8")
        ref_chars = len(ref_slice)

    summary = {
        "pdf": pdf_path.name,
        "gaps": gaps,
        "references_detected": bool(ref_chars),
        "unrendered_pages": max(0, num_pages - max_thumb_pages),
        "pages": num_pages,
        "thumbnails_rendered": min(num_pages, max_thumb_pages),
        "embedded_images": len(images_manifest),
        "references_chars": ref_chars,
    }
    (out_dir / "extract_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract PDF text, thumbnails, embedded images, and references.")
    ap.add_argument("pdf", type=Path, help="Path to input PDF")
    ap.add_argument("-o", "--out", type=Path, required=True, help="Output run directory")
    ap.add_argument("--max-pages", type=int, default=40, help="Max page thumbnails to render (default: 40)")
    ap.add_argument("--dpi", type=int, default=120, help="Thumbnail DPI (default: 120)")
    args = ap.parse_args()

    if not args.pdf.is_file():
        sys.stderr.write(f"ERROR: PDF not found: {args.pdf}\n")
        return 2

    res = extract_pdf(args.pdf, args.out, max_thumb_pages=args.max_pages, dpi=args.dpi)
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
