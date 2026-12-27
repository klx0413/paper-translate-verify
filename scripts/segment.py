#!/usr/bin/env python3
"""Segment: split the extracted source into paragraph-level segments.

Each segment gets a stable seg_id, a locator (page/para/block), the source
text, and extracted features (numbers, number-units, citations, formulas,
negation cues, abbreviations, term candidates) used by the audit later.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

_PAGE_SPLIT = re.compile(r"\f")
_BLANK = re.compile(r"\n\s*\n")


def _section_of(heading_text):
    t = heading_text.lower()
    if any(k in t for k in ("abstract", "摘要")):
        return "abstract"
    if any(k in t for k in ("introduction", "intro", "引言", "前言")):
        return "introduction"
    if any(k in t for k in ("method", "methods", "materials", "experiment",
                            "方法", "材料", "实验")):
        return "methods"
    if any(k in t for k in ("result", "结果")):
        return "results"
    if any(k in t for k in ("discussion", "讨论")):
        return "discussion"
    if any(k in t for k in ("conclusion", "conclusions", "结论", "summary", "总结")):
        return "conclusion"
    if any(k in t for k in ("reference", "参考文献", "bibliography")):
        return "references"
    if any(k in t for k in ("figure", "table", "图", "表")):
        return "captions"
    if any(k in t for k in ("appendix", "附录", "supplement")):
        return "appendix"
    return "body"


def _looks_like_heading(line):
    line = line.strip()
    if not line:
        return False
    if re.match(r"^\d+(\.\d+)*\s", line):
        return True
    if re.match(r"^(abstract|introduction|methods?|results?|discussion|conclusion|references?|appendix|acknowledg)",
                line, re.IGNORECASE):
        return True
    # all-caps short line
    if len(line) < 90 and line.isupper() and len(line.split()) < 12:
        return True
    return False


def _split_source(text):
    """Return list of (page_no, section, block_index, block_text)."""
    pages = _PAGE_SPLIT.split(text)
    blocks = []
    for page_no, page_text in enumerate(pages, start=1):
        for para in _BLANK.split(page_text):
            para = para.strip()
            if not para:
                continue
            lines = [ln for ln in para.splitlines() if ln.strip()]
            if not lines:
                continue
            section = _section_of(para)
            # if first line is a heading, keep it in the same block but tag section
            if _looks_like_heading(lines[0]):
                section = _section_of(lines[0])
            blocks.append({
                "page": page_no,
                "section": section,
                "text": para,
            })
    return blocks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    source_path = os.path.join(args.work, "source.txt")
    if not os.path.isfile(source_path):
        print("source.txt not found; run prepare.py first", file=sys.stderr)
        sys.exit(2)
    text = common.read_text(source_path)

    blocks = _split_source(text)
    segments = []
    for i, blk in enumerate(blocks, start=1):
        seg_id = "p%d" % i
        src = blk["text"]
        segments.append({
            "seg_id": seg_id,
            "locator": {
                "page": blk["page"],
                "section": blk["section"],
                "block": i,
            },
            "source": src,
            "numbers": common.extract_numbers(src),
            "number_units": common.extract_number_units(src),
            "citations": common.extract_citations(src),
            "formulas": common.extract_formulas(src),
            "negation_cues": common.extract_negation_cues(src),
            "abbreviations": common.extract_abbreviations(src),
            "term_candidates": common.extract_term_candidates(src),
        })

    out = {
        "segment_count": len(segments),
        "segments": segments,
    }
    common.write_json(args.output, out)
    print("segments=%d" % len(segments))
    return 0


if __name__ == "__main__":
    sys.exit(main())
