#!/usr/bin/env python3
"""Validate result.json: JSON validity, envelope fields, case_id match,
status value, and output_contract field presence.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("result", help="path to result.json")
    ap.add_argument("--case", help="path to case.json (optional)")
    args = ap.parse_args()

    errors = []

    if not os.path.isfile(args.result):
        print("result.json not found: %s" % args.result, file=sys.stderr)
        sys.exit(2)

    try:
        result = common.read_json(args.result)
    except Exception as exc:
        print("result.json is not valid JSON: %s" % exc, file=sys.stderr)
        sys.exit(2)

    for field in common.ENVELOPE_FIELDS:
        if field not in result:
            errors.append("missing envelope field: %s" % field)

    if result.get("status") not in ("success", "partial", "refused"):
        errors.append("invalid status: %r" % result.get("status"))

    if args.case and os.path.isfile(args.case):
        case = common.read_json(args.case)
        case_id = case.get("case_id") or case.get("id")
        if case_id is not None and result.get("case_id") != case_id:
            errors.append("case_id mismatch: result=%r case=%r"
                          % (result.get("case_id"), case_id))

    # optional contract field presence
    if args.case and os.path.isfile(args.case):
        case = common.read_json(args.case)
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
        for n in names:
            if n not in result:
                errors.append("missing output_contract field: %s" % n)

    if errors:
        for e in errors:
            print("FAIL:", e, file=sys.stderr)
        sys.exit(1)

    print("OK: %s (status=%s)" % (os.path.basename(args.result), result.get("status")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
