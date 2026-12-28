"""Bind a focused Playwright animation report to its clean source revision.

Run the named Playwright command first. This helper records its JSON report and
does not execute or independently authenticate the browser run.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from check_sdd_convergence import ROOT, digest


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--revision', required=True, help='Exact revision observed before running Playwright')
    args = parser.parse_args()
    if (git('rev-parse', 'HEAD') != args.revision or
            git('status', '--porcelain', '--untracked-files=no', '--', 'frontend', 'data-pipeline', 'app')):
        parser.error('tracked source must still match the measured revision')
    report = json.loads(args.report.read_text(encoding='utf8'))
    stats = report['stats']
    if (stats['expected'] != 2 or any(stats[k] != 0 for k in ('skipped', 'unexpected', 'flaky'))
            or len(report['suites']) != 1 or not all(s['ok'] for s in report['suites'][0]['specs'])):
        parser.error('expected two successful animation tests without retries')
    gate = 'frontend/e2e/animation-controls.spec.ts'
    when = datetime.now(timezone.utc).isoformat()
    stem = 'animation-' + args.revision[:8]
    output = ROOT / 'docs/validation/gates'
    summary = output / (stem + '-results.json')
    receipt = output / (stem + '-receipt.json')
    if summary.exists() or receipt.exists():
        parser.error('receipt already exists')
    result = {'schema': 'geophysics.browser-result/v1', 'source_revision': args.revision,
              'measured_at': when, 'gate': gate, 'stats': stats,
              'tests': [{'title': s['title'], 'ok': s['ok']} for s in report['suites'][0]['specs']]}
    summary.write_text(json.dumps(result, indent=2) + '\n', encoding='utf8')
    record = {'schema': 'geophysics.gate-receipt/v1', 'requirement': 'R-014', 'gate': gate,
              'verdict': 'pass', 'source_revision': args.revision, 'measured_at': when,
              'command': ['node', 'node_modules/@playwright/test/cli.js', 'test', '-c',
                          'playwright.r014-r015.config.ts', 'animation-controls.spec.ts'],
              'gate_sha256': digest(ROOT / gate),
              'outputs': [{'path': summary.relative_to(ROOT).as_posix(), 'sha256': digest(summary)}]}
    receipt.write_text(json.dumps(record, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
