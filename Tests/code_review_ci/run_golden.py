"""Golden-fixture regression check for the Claude functional-review job (needs a real Claude login/token).

Runs the review (``run_review.sh``) over fixtures with known planted bugs plus a clean control and asserts:
  * every planted bug is reported against the right file, near the planted line;
  * the clean file gets no findings;
  * exit code and VERDICT line are right (1 / FAIL with bugs; 0 / PASS for the clean file alone).

LLM output varies, so it asserts "a finding for file X near line N", never exact text, and the whole check
is retried once. The code under test (``--code``) and the fixtures (``--fixtures``) are deliberately separate
arguments so CI can take the fixtures from a trusted branch while testing code from a pull request.

Usage: python run_golden.py --code PyICE/plugins/code_review_ci --fixtures Tests/code_review_ci/fixtures [--attempts 2]
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile


def _load_split_review(code_dir):
    spec = importlib.util.spec_from_file_location("split_review_golden", os.path.join(code_dir, "split_review.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lines_mentioned(body):
    """Line numbers a finding body mentions, e.g. 'line 10', 'lines 7-10' (every number in the range ends)."""
    numbers = []
    for match in re.finditer(r"\blines?\s+(\d+)(?:\s*[-–]\s*(\d+))?", body, flags=re.I):
        numbers.append(int(match.group(1)))
        if match.group(2):
            numbers.append(int(match.group(2)))
    return numbers


def check_findings(sections, manifest, matcher):
    """Return a list of problems (empty = all expectations met).

    ``sections`` is [(header_path, body)] from the review; ``matcher(a, b)`` compares paths.
    """
    problems = []
    tolerance = manifest.get("tolerance", 3)
    for name, spec in manifest["bugs"].items():
        bodies = [b for h, b in sections if matcher(h, name)]
        if not bodies:
            problems.append(f"{name}: no finding reported")
            continue
        near = [n for body in bodies for n in lines_mentioned(body) if abs(n - spec["line"]) <= tolerance]
        if not near:
            problems.append(f"{name}: findings do not mention a line within {tolerance} of {spec['line']}")
    for name in manifest["clean"]:
        if any(matcher(h, name) for h, _ in sections):
            problems.append(f"{name}: clean control file was flagged")
    return problems


def run_review(run_review_sh, workdir, file_list):
    env = dict(os.environ, FILES_LIST=file_list, SELFTEST="0", MAX_FILES="0")
    env.pop("BASE_REF", None)
    result = subprocess.run(["bash", run_review_sh], cwd=workdir, env=env, capture_output=True, text=True,
                            timeout=1800, check=False)
    review_path = os.path.join(workdir, "review.txt")
    review = ""
    if os.path.exists(review_path):
        with open(review_path, encoding="utf-8") as f:
            review = f.read()
    return result.returncode, review, result.stdout + result.stderr


def one_attempt(code_dir, fixtures_dir, manifest, split_review):
    """Run both reviews once. Returns (problems, log)."""
    problems, log = [], []
    work = tempfile.mkdtemp(prefix="golden_")
    try:
        shutil.copytree(fixtures_dir, os.path.join(work, "fixtures"))
        run_sh = os.path.join(code_dir, "run_review.sh")
        names = sorted(manifest["bugs"]) + list(manifest["clean"])
        with open(os.path.join(work, "all.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("".join(f"fixtures/{n}\n" for n in names))
        with open(os.path.join(work, "clean.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("".join(f"fixtures/{n}\n" for n in manifest["clean"]))

        rc, review, output = run_review(run_sh, work, "all.txt")
        log.append("=== review of bug fixtures + clean control ===\n" + review + f"\n(exit {rc})")
        if rc != 1:
            problems.append(f"bug run: expected exit 1, got {rc}")
        if not review.rstrip().endswith("VERDICT: FAIL"):
            problems.append("bug run: review does not end with 'VERDICT: FAIL'")
        problems += check_findings(split_review.parse_sections(review), manifest, split_review.paths_match)

        rc, review, output = run_review(run_sh, work, "clean.txt")
        log.append("=== review of the clean control alone ===\n" + review + f"\n(exit {rc})")
        if rc != 0:
            problems.append(f"clean run: expected exit 0, got {rc}")
        if not review.rstrip().endswith("VERDICT: PASS"):
            problems.append("clean run: review does not end with 'VERDICT: PASS'")
        if split_review.parse_sections(review):
            problems.append("clean run: the clean control file was flagged")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return problems, "\n".join(log)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--code", required=True, help="folder containing run_review.sh and split_review.py to test")
    parser.add_argument("--fixtures", required=True, help="folder with the fixture files and expected.json")
    parser.add_argument("--attempts", type=int, default=2, help="whole-check attempts, to absorb model variance")
    parser.add_argument("--log", default="golden_review.log", help="where to write the review output")
    args = parser.parse_args(argv)

    code_dir, fixtures_dir = os.path.abspath(args.code), os.path.abspath(args.fixtures)
    with open(os.path.join(fixtures_dir, "expected.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    split_review = _load_split_review(code_dir)

    all_logs = []
    problems = ["no attempts were run"]
    for attempt in range(1, args.attempts + 1):
        problems, log = one_attempt(code_dir, fixtures_dir, manifest, split_review)
        all_logs.append(f"##### attempt {attempt}\n{log}\n" + ("PROBLEMS:\n" + "\n".join(problems) if problems else "OK"))
        print(f"Attempt {attempt}: " + ("PASS" if not problems else "FAIL\n  " + "\n  ".join(problems)))
        if not problems:
            break
    with open(args.log, "w", encoding="utf-8") as f:
        f.write("\n\n".join(all_logs))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
