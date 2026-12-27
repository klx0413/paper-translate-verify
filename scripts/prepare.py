#!/usr/bin/env python3
"""Prepare: locate the case source file and extract a plain-text layer.

Writes:
  /app/work/source.txt   extracted text
  /app/work/meta.json    case_id, source file, language guess, char count, page count

Exit codes: 0 ok; 2 source file missing; 3 no usable text layer (scan).
"""
import argparse
import json
import os
import re
import sys
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

TEXT_EXT = {".txt", ".md", ".markdown", ".tex", ".html", ".htm", ".xml", ".csv", ".json"}


def _find_source_file(input_root, case):
    """Return absolute path of the likely source document, or None."""
    root = os.path.abspath(input_root)
    # 1) explicit hints in case.json
    for key in ("source", "source_file", "paper", "document", "path", "file",
                "materials", "files", "inputs", "documents", "resources"):
        val = case.get(key)
        if isinstance(val, str):
            cand = val if os.path.isabs(val) else os.path.join(root, val)
            if os.path.isfile(cand):
                return cand
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, str):
                    cand = item if os.path.isabs(item) else os.path.join(root, item)
                    if os.path.isfile(cand):
                        return cand
                elif isinstance(item, dict):
                    for k2 in ("path", "file", "name", "url"):
                        if isinstance(item.get(k2), str):
                            cand = item[k2]
                            if not os.path.isabs(cand):
                                cand = os.path.join(root, cand)
                            if os.path.isfile(cand):
                                return cand
    # 2) scan the input directory for a document other than the contract files
    skip = {"case.json", "task.md", "config.json", "resources.yaml", "environment.yaml",
            "translation.json", "glossary.json", "result.json", "meta.json",
            "segments.json", "audit.json", "inventory.tsv", "repro_manifest.json"}
    candidates = []
    for name in os.listdir(root):
        if name in skip:
            continue
        full = os.path.join(root, name)
        if os.path.isfile(full) and not name.startswith("."):
            candidates.append(full)
    # prefer PDFs and known text files
    for full in candidates:
        if full.lower().endswith(".pdf"):
            return full
    for full in candidates:
        if os.path.splitext(full)[1].lower() in TEXT_EXT:
            return full
    if candidates:
        return candidates[0]
    return None


def _extract_pdf_text(path):
    """Return (text, page_count) or (None, 0) if no text layer."""
    # 1) try pdftotext if present
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", path, "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120,
        )
        if proc.returncode == 0 and proc.stdout:
            text = proc.stdout.decode("utf-8", errors="replace")
            pages = text.count("\f") + (1 if text.strip() else 0)
            return text, pages
    except Exception:
        pass
    # 2) naive text-layer extraction from PDF content streams
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None, 0
    pages = data.count(b"/Type /Page") or data.count(b"/Type/Page") or 0
    text = _naive_pdf_text(data)
    if text.strip():
        return text, pages
    return None, pages


def _naive_pdf_text(data):
    """Extract text from BT..ET blocks: (..)Tj and [..]TJ strings."""
    out = []
    # find BT...ET blocks (non-greedy, limited size)
    for block in re.finditer(rb"BT(?:(?!BT|ET).)*ET", data, flags=re.DOTALL):
        chunk = block.group(0)
        # (string) Tj
        for m in re.finditer(rb"\(((?:[^()\\]|\\.)*)\)\s*Tj", chunk):
            out.append(_pdf_str(m.group(1)))
        # [ (s1) (s2) ] TJ
        for m in re.finditer(rb"\[((?:[^\[\]\\]|\([^()\\]*\)|\\.)*)\]\s*TJ", chunk):
            arr = m.group(1)
            for s in re.finditer(rb"\(((?:[^()\\]|\\.)*)\)", arr):
                out.append(_pdf_str(s.group(1)))
        out.append("\n")
    return "".join(out)


def _pdf_str(raw):
    s = raw
    s = re.sub(rb"\\([()\\])", rb"\1", s)
    s = re.sub(rb"\\n", b"\n", s)
    return s.decode("latin-1", errors="replace")


def _guess_language(text):
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    ascii_chars = len(re.findall(r"[A-Za-z]", text))
    if cjk > ascii_chars and cjk > 50:
        return "zh"
    if ascii_chars > 0:
        return "en"
    return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--input-root", required=True)
    ap.add_argument("--work", required=True)
    args = ap.parse_args()

    common.ensure_dir(args.work)

    if not os.path.isfile(args.case):
        print(f"case.json not found: {args.case}", file=sys.stderr)
        sys.exit(2)
    case = common.read_json(args.case)
    case_id = case.get("case_id") or case.get("id") or "unknown"

    src = _find_source_file(args.input_root, case)
    if src is None:
        print("no source document found in input", file=sys.stderr)
        sys.exit(2)

    ext = os.path.splitext(src)[1].lower()
    pages = 0
    if ext == ".pdf":
        text, pages = _extract_pdf_text(src)
        if text is None or not text.strip():
            print("PDF has no usable text layer (likely a scan)", file=sys.stderr)
            sys.exit(3)
    elif ext in TEXT_EXT:
        text = common.read_text(src)
    else:
        # try to read as UTF-8 text anyway
        try:
            text = common.read_text(src)
        except Exception:
            text = ""
        if not text.strip():
            print(f"cannot read source as text: {src}", file=sys.stderr)
            sys.exit(3)

    common.write_text(os.path.join(args.work, "source.txt"), text)

    meta = {
        "case_id": case_id,
        "source_file": os.path.basename(src),
        "source_path": src,
        "language": _guess_language(text),
        "char_count": len(text),
        "page_count": pages,
        "extractor": "pdf-text-layer" if ext == ".pdf" else "plain",
    }
    common.write_json(os.path.join(args.work, "meta.json"), meta)
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
