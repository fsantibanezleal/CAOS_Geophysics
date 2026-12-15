# Template 0.15.017 readiness evidence: 2026-12-15

## Scope

This is a product-local readiness record for two template rules. It does not
adopt template 0.15.017, authorize a release, or qualify the application for
deployment. The pinned template remains 0.15.015 until its shell gate has zero
findings and the resulting captures have been reviewed.

## Implemented checks

- Notebook cell source is inspected after JSON decoding. C0 controls other than
  tab, line feed and carriage return, plus DEL, are rejected with the notebook
  path and cell number. This prevents a control encoded as a JSON escape from
  bypassing validation.
- Level-three comparison notebooks must declare known published classical or
  state-of-the-art method IDs. Missing IDs, unknown IDs, proposed beyond-SOTA
  methods and declarations on a different notebook level are rejected.
- Both rules have adversarial product regression tests. They extend the
  product-owned notebook checker; they do not replace its render-tolerance or
  task-root behavior with the upstream template implementation.

## Evidence

| Check | Result | Boundary |
|---|---|---|
| `python -m pytest tests/test_notebook_template_015017.py tests/adversarial/test_content_control_characters.py -q` | Pass | Focused guard regressions only. |
| `python scripts/check_notebooks.py` | Pass, 66 notebooks | Structure and metadata; does not replay notebooks or accept lesson depth. |
| `python scripts/check_content_standards.py` | Pass | Repository character rules; not product acceptance. |
| `python scripts/check_template_residue.py` | Pass, 2,735 tracked files | Template residue only. |
| `git diff --check` | Pass | Whitespace integrity only. |

The shell 0.26.4 report dated 2026-12-05 measured 1,684 states with zero
automated findings. Its manual capture review found a Focus figure-width defect;
the product has a targeted viewport regression and Focus-only correction. The
old report is not a fresh exact-head acceptance run, and the complete captures
have not been reviewed for this adoption. Therefore the version pin remains
0.15.015.

## Still open

Template adoption requires the exact current product shell gate to pass with
zero findings and a human review of its captures. Notebook acceptance separately
requires full bilingual coverage, lesson-depth review, fresh-kernel replay and
independent scientific review. These focused guard passes close none of those
release criteria.
