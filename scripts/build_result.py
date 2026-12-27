#!/usr/bin/env python3
"""Build result.json from the work directory, plus inventory.tsv and
repro_manifest.json. Merges model-written wording with deterministic evidence.
"""
import argparse
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_contract_fields(case):
    """Return list of field names from case.json's output_contract, if any."""
    oc = case.get("output_contract")
    names = []
    if isinstance(oc, dict):
        names = list(oc.keys())
    elif isinstance(oc, list):
        for item in oc:
            if isinstance(item, str):
                names.append(item)
            elif isinstance(item, dict) and "name" in item:
                names.append(item["name"])
    return names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    common.ensure_dir(args.work)
    common.ensure_dir(args.output)

    case = {}
    if os.path.isfile(args.case):
        case = common.read_json(args.case)
    case_id = case.get("case_id") or case.get("id") or "unknown"

    source_path = os.path.join(args.work, "source.txt")
    meta = common.read_json(os.path.join(args.work, "meta.json")) \
        if os.path.isfile(os.path.join(args.work, "meta.json")) else {}

    # ----- refuse fast-path: no readable source -----
    if not os.path.isfile(source_path) or not common.read_text(source_path).strip():
        result = common.envelope(
            case_id, "refused",
            status_reason="source document missing or has no usable text layer",
            sources=[meta.get("source_file", "")] if meta else [],
            limits=["No translation performed; see status_reason."],
        )
        result.update({
            "source_language": "unknown",
            "target_language": "zh",
            "glossary": {"entries": [], "unit_maps": []},
            "segments": [],
            "audit": {"segment_count": 0, "passed_count": 0,
                      "failed_count": 0, "issues": ["no_readable_source"],
                      "segment_results": []},
            "verification": {"term_consistency": "not_applicable",
                             "segment_coverage": "not_applicable"},
        })
        result = _merge_contract(result, case, args.work)
        common.write_json(os.path.join(args.output, "result.json"), result)
        _write_sidecars(args.output, result)
        print("status=refused")
        return 0

    # ----- normal path -----
    segments = common.read_json(os.path.join(args.work, "segments.json")).get("segments", [])
    glossary = common.read_json(os.path.join(args.work, "glossary.json")) \
        if os.path.isfile(os.path.join(args.work, "glossary.json")) else {"entries": [], "unit_maps": []}
    audit = common.read_json(os.path.join(args.work, "audit.json")) \
        if os.path.isfile(os.path.join(args.work, "audit.json")) else {"issues": [], "segment_results": []}

    translation_by_id = {}
    tr_path = os.path.join(args.work, "translation.json")
    if os.path.isfile(tr_path):
        for item in common.read_json(tr_path).get("segments", []):
            translation_by_id[item.get("seg_id")] = item

    audit_by_id = {r["seg_id"]: r for r in audit.get("segment_results", [])}

    result_segments = []
    for seg in segments:
        tr = translation_by_id.get(seg["seg_id"], {})
        ar = audit_by_id.get(seg["seg_id"], {})
        result_segments.append({
            "seg_id": seg["seg_id"],
            "locator": seg["locator"],
            "source": seg["source"],
            "translation": tr.get("translation", ""),
            "rationale": tr.get("rationale", ""),
            "uncertainty": tr.get("uncertainty", ""),
            "issues": ar.get("issues", ["missing_translation"]),
        })

    issues = list(audit.get("issues", []))
    status = "success" if not issues else "partial"
    if not translation_by_id:
        status = "partial"

    locked = [e for e in glossary.get("entries", []) if e.get("locked") and e.get("target")]
    verification = {
        "segment_coverage": {
            "source_segments": len(segments),
            "translated_segments": len(translation_by_id),
            "failed_segments": audit.get("failed_count", 0),
            "complete": status == "success",
        },
        "term_consistency": {
            "locked_terms": len(locked),
            "rule": "one source term -> one target across title/abstract/body/captions/conclusion",
            "checked_by": "audit.py per-segment missing_locked_term check",
        },
    }

    result = common.envelope(
        case_id, status,
        status_reason=("all segments passed verification" if status == "success"
                       else "some segments failed verification; see audit.issues"),
        sources=[meta.get("source_file", "")] if meta else [],
        uncertainty=_uncertainties(translation_by_id),
        change_records=[],
        limits=_limits(meta, len(segments)),
    )
    result.update({
        "source_language": meta.get("language", "unknown"),
        "target_language": "zh",
        "glossary": glossary,
        "segments": result_segments,
        "audit": {
            "segment_count": len(segments),
            "passed_count": audit.get("passed_count", 0),
            "failed_count": audit.get("failed_count", 0),
            "issues": issues,
            "segment_results": audit.get("segment_results", []),
        },
        "verification": verification,
    })

    result = _merge_contract(result, case, args.work)

    # backup previous result before overwrite
    prev = os.path.join(args.output, "result.json")
    if os.path.isfile(prev):
        try:
            with open(prev, "r", encoding="utf-8") as fh:
                common.write_json(os.path.join(args.work, "result.prev.json"),
                                  json.load(fh))
        except Exception:
            pass

    common.write_json(prev, result)
    _write_sidecars(args.output, result)
    print("status=%s segments=%d issues=%d" % (status, len(segments), len(issues)))
    return 0


def _uncertainties(translation_by_id):
    out = []
    for sid, tr in translation_by_id.items():
        u = tr.get("uncertainty", "")
        if u:
            out.append({"seg_id": sid, "uncertainty": u})
    return out


def _limits(meta, n_segments):
    return [
        "Terminology is locked only after it is written into glossary.json; candidates are hints.",
        "Negation/limitation check is keyword-based and cannot certify semantics; a human must review the cue list.",
        "Paragraph boundaries follow blank lines in the extracted text layer; column order and scanned pages may need manual correction.",
        "Source: %s, %d segments." % (meta.get("source_file", "unknown"), n_segments),
    ]


def _merge_contract(result, case, work):
    """Ensure every output_contract field name is present in result.

    Values come from (in priority order): model-written contract_values.json,
    existing result keys, then null. Null means 'contract field not yet filled';
    it is never fabricated.
    """
    contract_values = {}
    cv_path = os.path.join(work, "contract_values.json")
    if os.path.isfile(cv_path):
        try:
            cv = common.read_json(cv_path)
            if isinstance(cv, dict):
                contract_values = cv
        except Exception:
            pass
    for name in _collect_contract_fields(case):
        if name in result:
            continue
        result[name] = contract_values.get(name)
    return result


def _write_sidecars(outdir, result):
    result_path = os.path.join(outdir, "result.json")
    inv_rows = []
    for name in sorted(os.listdir(outdir)):
        full = os.path.join(outdir, name)
        if os.path.isfile(full):
            inv_rows.append({
                "file": name,
                "kind": os.path.splitext(name)[1].lstrip(".") or "txt",
                "size_bytes": os.path.getsize(full),
                "sha256": _sha256(full),
                "role": "final" if name == "result.json" else "artifact",
                "produced_by": "build_result.py",
            })
    lines = ["file\tkind\tsize_bytes\tsha256\trole\tproduced_by\n"]
    for r in inv_rows:
        lines.append("\t".join([r["file"], r["kind"], str(r["size_bytes"]),
                                r["sha256"], r["role"], r["produced_by"]]) + "\n")
    common.write_text(os.path.join(outdir, "inventory.tsv"), "".join(lines))

    manifest = {
        "schema_version": "repro-manifest/v1",
        "case_id": result["case_id"],
        "status": result["status"],
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "skill": "paper-translate-verify",
        "files": [r["file"] for r in inv_rows],
        "command": (
            "prepare.py -> segment.py -> glossary.py -> (model writes translation.json) "
            "-> audit.py -> build_result.py -> validate_result.py"
        ),
    }
    common.write_json(os.path.join(outdir, "repro_manifest.json"), manifest)


if __name__ == "__main__":
    sys.exit(main())
