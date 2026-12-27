#!/usr/bin/env python3
"""Glossary: build a term-candidate skeleton from the segments.

The model fills `target` and sets `locked: true` for terms to enforce.
This script only lists what actually appears in the source; it never invents
terms from a domain label.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def _collect(segments):
    """Return a dict: term -> {count, first_seen, sections, locked_candidates}."""
    terms = {}
    for seg in segments:
        section = seg["locator"]["section"]
        for cand in seg.get("term_candidates", []):
            e = terms.setdefault(cand, {
                "count": 0, "first_seen": seg["seg_id"], "sections": [],
            })
            e["count"] += 1
            if section not in e["sections"]:
                e["sections"].append(section)
    return terms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    seg_path = os.path.join(args.work, "segments.json")
    if not os.path.isfile(seg_path):
        print("segments.json not found; run segment.py first", file=sys.stderr)
        sys.exit(2)
    segments = common.read_json(seg_path).get("segments", [])

    terms = _collect(segments)
    # keep terms appearing at least twice OR appearing in a key section
    entries = []
    for term, info in sorted(terms.items(), key=lambda kv: (-kv[1]["count"], kv[0])):
        if info["count"] >= 2 or "abstract" in info["sections"] or "conclusion" in info["sections"]:
            entries.append({
                "source": term,
                "target": "",
                "locked": False,
                "first_seen": info["first_seen"],
                "count": info["count"],
                "sections": info["sections"],
            })

    out = {
        "entries": entries,
        "unit_maps": [],
        "note": ("Candidates are hints extracted from the source text only. "
                 "Fill `target` and set `locked:true` only for terms you confirm "
                 "appear in the source. One source term -> one target everywhere."),
    }
    common.write_json(args.output, out)
    print("glossary_entries=%d" % len(entries))
    return 0


if __name__ == "__main__":
    sys.exit(main())
