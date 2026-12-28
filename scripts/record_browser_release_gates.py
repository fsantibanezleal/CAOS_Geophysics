"""Run the named route and visual gates once and record portable measured evidence.

Outputs stay outside the checkout. This does not qualify the VPS or scientific methods.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
GATES = {
    "r012-r013": ("playwright.r012-r013.config.ts", "GEOPHYSICS_R012_R013_OUTPUT", 4),
    "r014-r015": ("playwright.r014-r015.config.ts", "GEOPHYSICS_R014_R015_OUTPUT", 23),
}
FILES = (
    "frontend/e2e/routes-shell.spec.ts", "frontend/e2e/selected-case-reactivity.spec.ts",
    "frontend/e2e/scientific-views.spec.ts", "frontend/e2e/animation-controls.spec.ts",
    "frontend/e2e/visual-matrix.spec.ts", "frontend/playwright.r012-r013.config.ts",
    "frontend/playwright.r014-r015.config.ts", "frontend/src/main.tsx", "frontend/src/lib/routes.json",
    "frontend/src/lib/deployment.ts", "frontend/src/styles.css", "frontend/vite.config.ts",
    "frontend/package.json", "frontend/package-lock.json", "scripts/check_single_origin.py",
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def write_new(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def test_cases(suites):
    for suite in suites:
        for spec in suite.get("specs", []):
            for test in spec["tests"]:
                yield {"file": Path(spec["file"]).name, "title": spec["title"], "status": test["status"]}
        yield from test_cases(suite.get("suites", []))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Fresh directory under E:/_Temp")
    parser.add_argument("--existing-reports", action="store_true", help="Seal existing reports from this exact clean source revision")
    parser.add_argument("--measured-revision", help="Full source commit used for existing reports")
    args = parser.parse_args()
    output = args.output.resolve()
    if (not output.is_relative_to(Path("E:/_Temp").resolve())
            or (output.exists() and not args.existing_reports) or (args.existing_reports and not output.is_dir())):
        parser.error("output must be a fresh directory under E:/_Temp, or existing reports with --existing-reports")
    if git("status", "--porcelain", "--untracked-files=no"):
        parser.error("tracked source must be clean before measurement")
    head = git("rev-parse", "HEAD")
    revision = args.measured_revision if args.existing_reports else head
    if not revision or len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        parser.error("existing reports require a full --measured-revision")
    if git("diff", "--name-only", revision, "HEAD", "--", "frontend", "scripts/check_single_origin.py"):
        parser.error("browser source differs from measured revision")
    tree = git("rev-parse", f"{revision}:frontend")
    hashes = {name: digest(ROOT / name) for name in FILES}
    output.mkdir(parents=True, exist_ok=args.existing_reports)
    reports = {}
    command = ["node", "node_modules/@playwright/test/cli.js", "test", "-c"]
    for name, (config, variable, expected) in GATES.items():
        folder = output / name
        folder.mkdir(exist_ok=args.existing_reports)
        env = {**os.environ, variable: str(folder), "TEMP": str(output), "TMP": str(output),
               "CAOS_VITE_CACHE_DIR": str(output / "vite-cache")}
        report = folder / "report.json"
        if not args.existing_reports:
            result = subprocess.run([*command, config], cwd=ROOT / "frontend", env=env, check=False)
            if result.returncode:
                return 1
        if not report.is_file():
            print(f"{name}: browser command failed", file=sys.stderr)
            return 1
        raw = json.loads(report.read_text(encoding="utf-8"))
        cases = list(test_cases(raw["suites"]))
        stats = raw["stats"]
        if (len(cases) != expected or any(case["status"] != "expected" for case in cases)
                or stats["expected"] != expected or any(stats[key] for key in ("skipped", "unexpected", "flaky"))):
            print(f"{name}: incomplete browser coverage", file=sys.stderr)
            return 1
        reports[name] = {"stats": {key: stats[key] for key in ("expected", "skipped", "unexpected", "flaky", "duration")},
                         "tests": cases, "raw_report_sha256": digest(report), "command": [*command, config]}
    origin = subprocess.run([sys.executable, "-B", "scripts/check_single_origin.py"], cwd=ROOT, check=False)
    if (origin.returncode or head != git("rev-parse", "HEAD")
            or git("status", "--porcelain", "--untracked-files=no")
            or hashes != {name: digest(ROOT / name) for name in FILES}):
        print("source changed or single-origin gate failed", file=sys.stderr)
        return 1
    write_new(output / "browser-gates.json", {
        "schema": "geophysics.browser-gate-results/v1", "source_revision": revision,
        "frontend_source_tree": tree, "measured_at": datetime.now(timezone.utc).isoformat(),
        "source_hashes_lf_normalized": hashes, "reports": reports, "single_origin": {"exit_code": 0},
        "limits": ["Local browser and source policy only; live host and scientific acceptance remain separate."],
    })
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
