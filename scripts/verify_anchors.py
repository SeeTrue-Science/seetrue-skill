#!/usr/bin/env python3
"""Deterministic code-anchor, URL provenance, and BibTeX sanity gate for SeeTrue local Skill.

Verifies:
  1. Every `code_anchor` (`relative/path:line` or `relative/path:start-end`) physically exists on disk
     inside `--repo` and returns the verbatim lines so hallucinated paths/lines are caught immediately.
  2. Every citation issue carries syntactically valid `http(s)://` evidence URLs (when provided).
  3. Optional `fixes.bib` has balanced braces and valid `@entry{key,` headers.
"""
from __future__ import annotations

import argparse
import json
import re
from urllib.parse import urlsplit
import sys
from pathlib import Path

_ANCHOR_RE = re.compile(r"^(.+?):(\d+)(?:-(\d+))?$")
_URL_RE = re.compile(r"^https?://[^\s]+$", re.I)
_BIB_ENTRY_RE = re.compile(r"@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,")


def verify_code_anchor(repo_root: Path, anchor: str) -> dict:
    raw = (anchor or "").strip()
    m = _ANCHOR_RE.match(raw)
    if not m:
        return {"anchor": raw, "status": "INVALID_ANCHOR", "reason": "Expected format path:line or path:start-end"}
    rel_path, s_str, e_str = m.group(1).strip(), m.group(2), m.group(3)
    start = int(s_str)
    end = int(e_str) if e_str else start
    if start < 1 or end < start:
        return {"anchor": raw, "status": "INVALID_ANCHOR", "reason": "Invalid line range"}

    if Path(rel_path).is_absolute() or ":" in rel_path:
        return {"anchor": raw, "status": "INVALID_ANCHOR"}
    target = (repo_root / rel_path).resolve()
    try:
        target.relative_to(repo_root.resolve())
    except ValueError:
        return {"anchor": raw, "status": "INVALID_ANCHOR", "reason": "Path escapes repo root"}

    if not target.is_file():
        return {"anchor": raw, "status": "INVALID_ANCHOR", "reason": f"File not found: {rel_path}"}

    lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()
    if end > len(lines):
        return {"anchor": raw, "status": "INVALID_ANCHOR", "reason": f"End line {end} > file length {len(lines)}"}

    clamped_end = min(len(lines), end, start + 24)
    snippet = "\n".join(f"{ln}: {lines[ln - 1]}" for ln in range(start, clamped_end + 1))
    return {
        "anchor": raw,
        "status": "VALID",
        "file_lines": len(lines),
        "snippet": snippet,
        "preview_truncated": end > clamped_end,
    }


def check_bib_file(bib_path: Path) -> dict:
    if not bib_path.is_file():
        return {"present": False}
    txt = bib_path.read_text(encoding="utf-8", errors="ignore")
    entries = _BIB_ENTRY_RE.findall(txt)
    depth = 0
    min_depth = 0
    for ch in txt:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            min_depth = min(min_depth, depth)
    balanced = depth == 0 and min_depth >= 0
    return {
        "present": True,
        "entry_count": len(entries),
        "keys": [k for _, k in entries[:50]],
        "braces_balanced": balanced,
        "status": "VALID" if (entries and balanced) else "WARN_SYNTAX",
    }


def valid_url(value):
    if not isinstance(value, str) or not _URL_RE.fullmatch(value):
        return False
    try:
        url = urlsplit(value)
        return bool(url.hostname and "." in url.hostname and not url.username
                    and url.port != 0 and re.fullmatch(r"[\w.-]+", url.hostname)
                    and all(url.hostname.split(".")))
    except ValueError:
        return False


def validate(data, rebuttal=None):
    if not isinstance(data, dict) or not isinstance(data.get("issues"), list):
        raise ValueError("Expected an issues array")
    ids = set()
    for item in data["issues"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid issue")
        for key in ("id", "title", "location", "claim_in_paper", "measured_finding"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError(f"Missing or invalid {key}")
        if item.get("track") not in ("code", "paper", "citations", "numerical"):
            raise ValueError("Invalid track")
        if item.get("severity") not in ("High", "Medium", "Note"):
            raise ValueError("Invalid severity")
        if item["id"].strip() in ids or item["id"] != item["id"].strip():
            raise ValueError("Duplicate or untrimmed id")
        ids.add(item["id"])
        if not isinstance(item.get("evidence_urls", []), list):
            raise ValueError("Invalid evidence_urls")
    if rebuttal is not None:
        if not isinstance(rebuttal, dict) or not isinstance(rebuttal.get("responses"), list):
            raise ValueError("Invalid responses")
        if not isinstance(rebuttal.get("spot_check"), str) or not rebuttal["spot_check"].strip():
            raise ValueError("Missing spot check")
        for row in rebuttal["responses"]:
            if not isinstance(row, dict) or row.get("id") not in ids:
                raise ValueError("Unexpected or duplicate response")
            if row.get("stance") not in ("REFUTE", "PARTIAL", "CONCEDE") or not (
                    isinstance(row.get("counter_evidence"), str) and row["counter_evidence"].strip()):
                raise ValueError("Invalid rebuttal")
            ids.remove(row["id"])
        if ids:
            raise ValueError("Missing rebuttal responses")


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify physical disk code anchors, URLs, and BibTeX syntax.")
    ap.add_argument("issues_json", type=Path, help="Path to candidate_issues.json")
    ap.add_argument("--repo", type=Path, default=None, help="Path to local code repository root")
    ap.add_argument("--bib", type=Path, default=None, help="Optional path to fixes.bib")
    ap.add_argument("-o", "--out", type=Path, default=None, help="Output JSON report path")
    ap.add_argument("--rebuttal", type=Path)
    args = ap.parse_args()

    if not args.issues_json.is_file():
        sys.stderr.write(f"ERROR: issues file not found: {args.issues_json}\n")
        return 2

    try:
        data = json.loads(args.issues_json.read_text(encoding="utf-8-sig"))
        reply = json.loads(args.rebuttal.read_text(encoding="utf-8-sig")) if args.rebuttal else None
        if args.rebuttal and reply is None:
            raise ValueError("Empty rebuttal")
        validate(data, reply)
    except (ValueError, TypeError, OSError) as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2
    issues = data["issues"]

    code_checks: list[dict] = []
    url_warnings: list[dict] = []

    for it in issues:
        if not isinstance(it, dict):
            continue
        iid = str(it.get("id") or "")
        track = str(it.get("track") or "").lower()
        anchor = str(it.get("code_anchor") or "").strip()
        if track == "code" or anchor:
            if args.repo and args.repo.is_dir():
                res = verify_code_anchor(args.repo, anchor)
                res["id"] = iid
                code_checks.append(res)
            else:
                code_checks.append({"id": iid, "anchor": anchor, "status": "SKIPPED_NO_REPO"})

        urls = it.get("evidence_urls") or []
        if isinstance(urls, list):
            bad = [u for u in urls if not valid_url(u)]
            if track == "citations" and not urls:
                url_warnings.append({"id": iid, "status": "UNVERIFIED_NO_SOURCE"})
            if bad:
                url_warnings.append({"id": iid, "invalid_urls": bad})

    result = {
        "total_issues": len(issues),
        "code_anchors_checked": sum(c["status"] != "SKIPPED_NO_REPO" for c in code_checks),
        "invalid_code_anchors": sum(1 for c in code_checks if c.get("status") == "INVALID_ANCHOR"),
        "code_checks": code_checks,
        "url_warnings": url_warnings,
        "bib_check": check_bib_file(args.bib) if args.bib else {"present": False},
    }

    if args.out:
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "total_issues": result["total_issues"],
        "code_anchors_checked": result["code_anchors_checked"],
        "invalid_code_anchors": result["invalid_code_anchors"],
        "url_warnings": len(url_warnings),
        "bib_status": result["bib_check"].get("status", "N/A"),
    }, ensure_ascii=False))
    if url_warnings or any(c["status"] != "VALID" for c in code_checks):
        return 1
    if args.bib and result["bib_check"].get("status") != "VALID":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
