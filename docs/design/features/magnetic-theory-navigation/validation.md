# Adversarial validation matrix

| requirement | adversarial check | gate |
| --- | --- | --- |
| MTN-001 | Remove a chapter from either route, alter grouped navigation, add a route/style/provider, or break the ES chapter labels; require mounted-page tests and both-language route matrix to fail. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |
| MTN-002 | Remove an equation, unit/symbol definition, derivation, implementation boundary, assumption or worked answer; require KaTeX and all-nine-chapter assertions to fail. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |
| MTN-003 | Add a data fetch, file input, fitted-result dependency, generated default or numeric metric to theory content; require source-contract checks and zero-write browser journeys to fail. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |
| MTN-004 | Duplicate a citation ID, change a pinned source URL, or replace method descriptions with packaging prose; require the registry and local-algorithm content checks to fail. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |
| MTN-005 | Break keyboard chapter selection or reasoning disclosure, KaTeX, theme/language rendering, horizontal containment or equation scrolling at either viewport; require the 16 browser contexts to fail. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |

## Executed acceptance

The adversarial wrapper passed. Its source suite, production build, and 16 browser contexts passed; each browser context inspected all nine frozen chapters. The external Playwright report records 16 passed, 0 failed/flaky/skipped, with 144 chapter screenshots. Passing this gate validates content and navigation only, not magnetic solver accuracy or release readiness.
