#!/usr/bin/env python3
"""Audit: deterministic checks that a translation kept what must survive.

Compares /app/work/translation.json against /app/work/segments.json and the
locked glossary. The model writes the wording; this script decides, per
segment, whether numbers, units, citation surfaces, formulas, locked terms,
and negation/limitation cues survived, and whether segments are fully covered.
"""
import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


# English cue -> acceptable Chinese markers. Keyword-level; the model must also
# verify semantics, this is a reminder to double-check negations/limits.
_NEGATION_MAP = {
    "cannot": ["不能", "无法", "不可", "未能"],
    "can not": ["不能", "无法", "不可", "未能"],
    "fails to": ["未能", "无法", "不能"],
    "does not": ["不", "未", "无", "没有", "非"],
    "do not": ["不", "未", "无", "没有", "非"],
    "did not": ["未", "不", "没有", "无"],
    "is not": ["不", "不是", "并非", "非"],
    "are not": ["不", "不是", "并非", "非"],
    "was not": ["不", "不是", "并非", "非"],
    "were not": ["不", "不是", "并非", "非"],
    "has not": ["未", "没有", "不"],
    "have not": ["未", "没有", "不"],
    "had not": ["未", "没有", "不"],
    "not": ["不", "未", "无", "没有", "非"],
    "no ": ["无", "没有", "不", "未"],
    "none": ["无", "没有", "无一"],
    "never": ["从未", "从未", "从不", "没有"],
    "neither": ["既非", "都不", "既不"],
    "nor": ["也不", "均不", "都不"],
    "without": ["没有", "无", "不"],
    "unlikely": ["不太可能", "不可能", "未必"],
    "only if": ["仅当", "只有", "仅"],
    "unless": ["除非"],
    "although": ["虽然", "尽管"],
    "though": ["虽然", "尽管"],
    "however": ["然而", "但是", "不过", "尽管如此"],
    "nevertheless": ["然而", "但是", "不过", "尽管如此"],
    "whereas": ["而", "然而", "反之"],
    "despite": ["尽管", "虽然"],
    "in contrast": ["相比之下", "相反", "与之相反"],
    "rather than": ["而非", "而不是"],
    "instead of": ["而非", "而不是"],
    "lack": ["缺乏", "缺少", "不足", "没有"],
    "absent": ["缺失", "缺乏", "没有"],
    "insufficient": ["不足", "不够"],
    "rarely": ["很少", "罕见"],
    "seldom": ["很少", "罕见"],
}


def _has_negation_marker(cue, translation):
    markers = _NEGATION_MAP.get(cue)
    if not markers:
        return True
    return any(m in translation for m in markers)


def _check_segment(seg, tr, glossary_terms):
    issues = []
    source = seg["source"]
    if tr is None:
        return ["missing_translation"]

    translation = tr.get("translation", "")

    # 1) numbers: multiset equality (grouping separators ignored)
    src_nums = sorted(common.number_multiset(source))
    tr_nums = sorted(common.number_multiset(translation))
    if src_nums != tr_nums:
        missing = [n for n in src_nums if n not in tr_nums]
        extra = [n for n in tr_nums if n not in src_nums]
        detail = []
        if missing:
            detail.append("missing_numbers=" + ",".join(missing[:12]))
        if extra:
            detail.append("extra_numbers=" + ",".join(extra[:12]))
        issues.append("number_mismatch:" + ";".join(detail))

    # 2) citation surfaces must survive (fullwidth parens normalized)
    for c in seg.get("citations", []):
        if common.normalize_text(c) not in common.normalize_text(translation):
            issues.append("missing_citation:" + c)

    # 3) formulas must survive verbatim
    for f in seg.get("formulas", []):
        if f not in translation:
            issues.append("missing_formula:" + f)

    # 4) units: each number-unit pair's unit symbol must appear
    for nu in seg.get("number_units", []):
        if nu["unit"] not in translation:
            issues.append("missing_unit:" + nu["unit"])

    # 5) locked glossary terms whose source appears here must show their target
    for term in glossary_terms:
        src_term, target = term["source"], term["target"]
        if not term.get("locked") or not target:
            continue
        if src_term in common.normalize_text(source).lower():
            if target not in translation:
                issues.append("missing_locked_term:" + src_term + "->" + target)

    # 6) negation/limitation cues
    for cue in seg.get("negation_cues", []):
        if not _has_negation_marker(cue, translation):
            issues.append("missing_negation:" + cue)

    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    seg_path = os.path.join(args.work, "segments.json")
    if not os.path.isfile(seg_path):
        print("segments.json not found", file=sys.stderr)
        sys.exit(2)
    segments = common.read_json(seg_path).get("segments", [])

    # glossary is optional at audit time (model may not have filled it yet)
    glossary_terms = []
    gl_path = os.path.join(args.work, "glossary.json")
    if os.path.isfile(gl_path):
        glossary_terms = common.read_json(gl_path).get("entries", [])

    # translation is required; if missing, every segment fails coverage
    tr_path = os.path.join(args.work, "translation.json")
    translation_by_id = {}
    if os.path.isfile(tr_path):
        for item in common.read_json(tr_path).get("segments", []):
            translation_by_id[item.get("seg_id")] = item
    else:
        print("translation.json not found", file=sys.stderr)

    src_ids = [s["seg_id"] for s in segments]
    tr_ids = list(translation_by_id.keys())

    issues = []
    segment_results = []
    for seg in segments:
        tr = translation_by_id.get(seg["seg_id"])
        seg_issues = _check_segment(seg, tr, glossary_terms)
        segment_results.append({
            "seg_id": seg["seg_id"],
            "passed": len(seg_issues) == 0,
            "issues": seg_issues,
        })
        for it in seg_issues:
            issues.append(seg["seg_id"] + ": " + it)

    # coverage: extra or missing seg_ids
    missing_ids = [i for i in src_ids if i not in tr_ids]
    extra_ids = [i for i in tr_ids if i not in src_ids]
    for i in missing_ids:
        issues.append(i + ": missing_translation")
        segment_results.append({"seg_id": i, "passed": False, "issues": ["missing_translation"]})
    for i in extra_ids:
        issues.append(i + ": extra_segment_id")

    out = {
        "segment_count": len(src_ids),
        "passed_count": sum(1 for r in segment_results if r.get("passed")),
        "failed_count": sum(1 for r in segment_results if not r.get("passed")),
        "issues": issues,
        "segment_results": segment_results,
    }
    common.write_json(args.output, out)
    print("passed=%d failed=%d issues=%d"
          % (out["passed_count"], out["failed_count"], len(issues)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
