#!/usr/bin/env python3
"""Self-test: run the full pipeline on examples/minimal (a synthetic case).

Verifies two things:
  1. a correct translation passes every check (audit issues == 0, status success);
  2. a tampered translation that drops a number and a locked term is caught.

This example is synthetic and is NOT an official contest case or answer.
"""
import json
import os
import shutil
import subprocess
import sys

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(SKILL_ROOT, "examples", "minimal")


def run(args, cwd=None):
    proc = subprocess.run(
        [sys.executable] + args,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd,
    )
    return proc.returncode, proc.stdout.decode("utf-8", "replace"), \
        proc.stderr.decode("utf-8", "replace")


def script(name):
    return os.path.join(SKILL_ROOT, "scripts", name)


def main():
    failures = []

    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--tmp-root", default=None,
                    help="parent dir for temporary work/output dirs (default: system temp)")
    args = ap.parse_args()
    tmp_root = args.tmp_root or os.path.join(SKILL_ROOT, ".selftest-tmp")
    os.makedirs(tmp_root, exist_ok=True)

    # deterministic unique dirs via os.makedirs (avoid tempfile.mkdtemp quirks)
    tag = "paper-translate-verify-%d" % os.getpid()
    work = os.path.join(tmp_root, tag + "-work")
    outdir = os.path.join(tmp_root, tag + "-out")
    for d in (work, outdir):
        if os.path.exists(d):
            shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
    try:
        case = os.path.join(EXAMPLE, "case.json")

        # 1) prepare
        rc, so, se = run([script("prepare.py"), "--case", case,
                          "--input-root", EXAMPLE, "--work", work])
        if rc != 0 or not os.path.isfile(os.path.join(work, "source.txt")):
            failures.append("prepare.py rc=%d stderr=%s" % (rc, se.strip()))

        # 2) segment
        rc, so, se = run([script("segment.py"), "--work", work,
                          "--output", os.path.join(work, "segments.json")])
        if rc != 0:
            failures.append("segment.py rc=%d" % rc)

        # 3) glossary skeleton, then lock terms from the reference
        rc, so, se = run([script("glossary.py"), "--work", work,
                          "--output", os.path.join(work, "glossary.json")])
        if rc != 0:
            failures.append("glossary.py rc=%d" % rc)
        ref_glossary = json.load(open(os.path.join(EXAMPLE, "glossary.json"),
                                      encoding="utf-8"))
        with open(os.path.join(work, "glossary.json"), "w", encoding="utf-8") as fh:
            json.dump(ref_glossary, fh, ensure_ascii=False, indent=2)

        # 4) correct translation -> audit should pass
        ref_tr = json.load(open(os.path.join(EXAMPLE, "translation.json"),
                                encoding="utf-8"))
        tr_path = os.path.join(work, "translation.json")
        with open(tr_path, "w", encoding="utf-8") as fh:
            json.dump(ref_tr, fh, ensure_ascii=False, indent=2)

        rc, so, se = run([script("audit.py"), "--work", work,
                          "--output", os.path.join(work, "audit.json")])
        audit = json.load(open(os.path.join(work, "audit.json"), encoding="utf-8"))
        if rc != 0 or audit.get("issues"):
            failures.append("good translation failed audit: %s"
                            % audit.get("issues", [])[:3])

        # 5) build + validate
        rc, so, se = run([script("build_result.py"), "--case", case, "--work", work,
                          "--output", outdir])
        if rc != 0:
            failures.append("build_result.py rc=%d" % rc)
        result = json.load(open(os.path.join(outdir, "result.json"), encoding="utf-8"))
        if result.get("status") != "success":
            failures.append("expected status success, got %r" % result.get("status"))
        rc, so, se = run([script("validate_result.py"),
                          os.path.join(outdir, "result.json"), "--case", case])
        if rc != 0:
            failures.append("validate_result.py rc=%d" % rc)

        # 6) tampered translation -> audit must catch it
        tampered = json.loads(json.dumps(ref_tr))
        tampered["segments"][0]["translation"] = \
            tampered["segments"][0]["translation"].replace("0.8", "").replace(
                "结合亲和力", "绑定亲和力")
        with open(tr_path, "w", encoding="utf-8") as fh:
            json.dump(tampered, fh, ensure_ascii=False, indent=2)
        rc, so, se = run([script("audit.py"), "--work", work,
                          "--output", os.path.join(work, "audit.json")])
        audit2 = json.load(open(os.path.join(work, "audit.json"), encoding="utf-8"))
        caught = any("number_mismatch" in i for i in audit2.get("issues", [])) and \
            any("missing_locked_term" in i for i in audit2.get("issues", []))
        if not audit2.get("issues") or not caught:
            failures.append("tampered translation was not caught: %s"
                            % audit2.get("issues", [])[:4])
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(outdir, ignore_errors=True)

    if failures:
        print("FAIL")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("PASS: pipeline runs, good translation accepted, tampered translation caught")
    return 0


if __name__ == "__main__":
    sys.exit(main())
