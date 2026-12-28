# Magnetic inversion theory in existing research pages

This integrates the existing reviewed nine-chapter magnetic course content into
Methodology and Implementation without requiring a fitted result. It does not
replace the verified-result course, execute a solve or assert numerical acceptance.

Legacy requirement IDs MTN-01 through MTN-05 are retained in their listed order.

| ID | statement | gate |
| --- | --- | --- |
| MTN-001 | THE Methodology and Implementation pages SHALL expose all nine chapters in EN/ES through shared shell navigation; SHALL NOT add a route, CSS, palette, font or citation provider. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |
| MTN-002 | EACH chapter SHALL retain its physical equation, explicit symbol/units, extended derivation, source-linked implementation boundary, assumptions and worked question. Arithmetic examples SHALL remain teaching and SHALL NOT be presented as returned metrics. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |
| MTN-003 | THE theory pages SHALL render without a MagneticView, network result, file input, credentials, synthetic fitted object or inferred default generation. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |
| MTN-004 | REFERENCES SHALL resolve once through the root citation registry to pinned primary sources. The implementation page SHALL explain local algorithms rather than present file packaging as a substitute for science. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |
| MTN-005 | NATIVE keyboard chapter/reasoning controls, KaTeX equations, readable prose and bounded equation scrolling SHALL work in light/dark, EN/ES, phone/desktop. | `tests/adversarial/test_magnetic_theory_navigation_sdd.py::test_adversarial_magnetic_theory_navigation` |

Render acceptance is not scientific, aesthetic or deployment acceptance.
