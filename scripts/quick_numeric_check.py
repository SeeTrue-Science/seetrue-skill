#!/usr/bin/env python3
"""Lightweight public-knowledge numeric & figure sanity screener for SeeTrue local Skill.

Performs two transparent, textbook checks to give the Reviewer concrete starting leads:
  1. Image near-duplicate screen (64-bit dHash across rotations & flips) on extracted PDF images.
  2. Exact repeated numeric-row scanner across extracted PDF pages and optional CSV/TSV/XLSX files.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None  # type: ignore

_NUM_RE = re.compile(r"(?<![A-Za-z0-9_])[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?%?")


def _screenable(nums: list[str]) -> bool:
    precise = sum("." in n or "e" in n.lower() for n in nums)
    return len(nums) >= 4 and precise >= 2 and len(set(nums)) >= 3


def _dhash64(img: "Image.Image") -> int:
    gray = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(gray.getdata())
    bits = 0
    for r in range(8):
        row = px[r * 9 : (r + 1) * 9]
        for c in range(8):
            bits = (bits << 1) | (1 if row[c] > row[c + 1] else 0)
    return bits


def _hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def screen_images(images_dir: Path, max_hamming: int = 6, gaps=None) -> list[dict]:
    gaps = [] if gaps is None else gaps
    if Image is None or not images_dir.is_dir():
        gaps.append("Pillow or image directory missing")
        return []
    files = sorted(p for p in images_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
    if len(files) > 120:
        gaps.append(f"{len(files)-120} images beyond limit")
    if len(files) < len(list(images_dir.iterdir())):
        gaps.append("unsupported image formats")
    hashes: list[tuple[str, int, list[tuple[str, int]]]] = []
    for fp in files[:120]:
        try:
            with Image.open(fp) as im:
                if im.width < 64 or im.height < 64:
                    gaps.append(f"{fp.name} too small")
                    continue
                base = _dhash64(im)
                variants = [
                    ("0deg", base),
                    ("90deg", _dhash64(im.rotate(90, expand=True))),
                    ("180deg", _dhash64(im.rotate(180, expand=True))),
                    ("270deg", _dhash64(im.rotate(270, expand=True))),
                    ("flip_h", _dhash64(im.transpose(Image.Transpose.FLIP_LEFT_RIGHT))),
                ]
                hashes.append((fp.name, base, variants))
        except Exception as exc:
            gaps.append(f"{fp.name} {type(exc).__name__}")

    leads: list[dict] = []
    for i in range(len(hashes)):
        name_a, base_a, _ = hashes[i]
        for j in range(i + 1, len(hashes)):
            name_b, _, vars_b = hashes[j]
            best_t, best_d = min(((t, _hamming(base_a, h)) for t, h in vars_b), key=lambda x: x[1])
            if best_d <= max_hamming:
                leads.append({
                    "image_a": f"images/{name_a}",
                    "image_b": f"images/{name_b}",
                    "transform": best_t,
                    "hamming_distance": best_d,
                })
    leads.sort(key=lambda x: x["hamming_distance"])
    if len(leads) > 30:
        gaps.append("showing first 30 image pairs")
    return leads[:30]


def screen_repeated_numeric_rows(pages_md: Path, data_dir: Path | None = None, gaps=None) -> list[dict]:
    gaps = [] if gaps is None else gaps
    if not pages_md.is_file():
        gaps.append("pages.md missing")
    buckets: dict[tuple[str, ...], list[dict]] = defaultdict(list)

    aligned = pages_md.with_name("numeric_rows.txt")
    source = aligned if aligned.is_file() else pages_md
    if source.is_file():
        cur_page = 0
        for raw in source.read_text(encoding="utf-8", errors="ignore").splitlines():
            m_pg = re.match(r"^<!-- PAGE (\d+) -->", raw.strip())
            if m_pg:
                cur_page = int(m_pg.group(1))
                continue
            nums = _NUM_RE.findall(raw.replace("−", "-"))
            if _screenable(nums):
                key = tuple(nums)
                buckets[key].append({"source": f"p.{cur_page}", "line": raw.strip()[:140]})

    def scan(rows, source):
        for idx, row in enumerate(rows, 1):
            if idx > 2000:
                gaps.append(f"{source} truncated at 2000 rows")
                break
            values = [str(v).strip().replace("−", "-") for v in row if v is not None]
            nums = [v for v in values if _NUM_RE.fullmatch(v)]
            if _screenable(nums):
                buckets[tuple(nums)].append({"source": f"{source}:R{idx}", "line": ", ".join(values)[:140]})

    if data_dir and not data_dir.is_dir():
        gaps.append("data directory missing")
    if data_dir and data_dir.is_dir():
        for fp in sorted(data_dir.rglob("*")):
            if not fp.is_file() or not fp.resolve().is_relative_to(data_dir.resolve()):
                continue
            name = fp.relative_to(data_dir).as_posix()
            ext = fp.suffix.lower()
            try:
                if ext == ".xlsx":
                    from openpyxl import load_workbook
                    book = load_workbook(fp, read_only=True, data_only=True, keep_links=False)
                    try:
                        gaps.append(f"{name} cached values only, uncached formulas omitted")
                        for sheet in book.worksheets:
                            scan(sheet.values, f"{name}/{sheet.title}")
                    finally:
                        book.close()
                elif ext in (".csv", ".tsv"):
                    with fp.open(encoding="utf-8-sig", newline="") as fh:
                        scan(csv.reader(fh, delimiter="\t" if ext == ".tsv" else ","), name)
                else:
                    gaps.append(f"{name} unsupported")
            except Exception as exc:
                gaps.append(f"{name} {type(exc).__name__} {getattr(exc, 'name', '')}")

    leads = []
    for key, hits in buckets.items():
        if len(hits) >= 2:
            leads.append({
                "numeric_tuple": list(key),
                "occurrences": len(hits),
                "locations": hits[:6],
            })
    leads.sort(key=lambda x: (-len(x["numeric_tuple"]), -x["occurrences"]))
    if len(leads) > 25:
        gaps.append("showing first 25 repeated tuples")
    return leads[:25]


def main() -> int:
    ap = argparse.ArgumentParser(description="Run lightweight image & repeated-row sanity checks.")
    ap.add_argument("run_dir", type=Path, help="Run directory created by extract_paper.py")
    ap.add_argument("--data", type=Path, default=None, help="Optional directory containing supplementary CSV/TSV/XLSX files")
    ap.add_argument("--max-hamming", type=int, default=6, help="Max dHash Hamming distance for image pairs (default: 6)")
    args = ap.parse_args()

    gaps = []
    manifest = args.run_dir / "images_manifest.json"
    images = json.loads(manifest.read_text(encoding="utf8"))["images"] if manifest.exists() else []
    if not manifest.exists():
        gaps.append("image manifest missing")
    img_leads = screen_images(args.run_dir / "images", max_hamming=args.max_hamming, gaps=gaps)
    row_leads = screen_repeated_numeric_rows(args.run_dir / "pages.md", data_dir=args.data, gaps=gaps)

    out = {
        "image_near_duplicates": img_leads,
        "repeated_numeric_rows": row_leads,
        "gaps": gaps,
        "reused_images": [i for i in images if len(i.get("placements", [])) > 1],
        "pil_available": Image is not None,
    }
    out_path = args.run_dir / "quick_screen.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "out": str(out_path),
        "image_near_duplicates": len(img_leads),
        "repeated_numeric_rows": len(row_leads),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
