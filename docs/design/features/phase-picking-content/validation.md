# Adversarial validation matrix

| requirement | adversarial check | gate |
| --- | --- | --- |
| PPC-001 | Remove one legacy chapter, duplicate a picker, add a fourth method group, or add a visible tab beyond the bounded sibling set; require navigation and rendered QA to fail. | `tests/adversarial/test_phase_picking_content_sdd.py::test_adversarial_phase_picking_content` |
| PPC-002 | Change counts to physical velocity without response correction, remove epoch/QC provenance, label STA/LTA as a P/S classifier, or remove the independent analyst comparison; require bilingual content and rendered method checks to fail. | `tests/adversarial/test_phase_picking_content_sdd.py::test_adversarial_phase_picking_content` |
| PPC-003 | Replace the documented 1D encoder-decoder, softmax, Gaussian targets or cross-entropy with a different architecture, or imply that literature settings mean a trained product checkpoint; require M13 content assertions to fail. | `tests/adversarial/test_phase_picking_content_sdd.py::test_adversarial_phase_picking_content` |
| PPC-004 | Reuse events or stations across evaluation splits, change thresholds after validation, omit misses/confusions, or state an unmeasured score; require evaluation-language checks to fail. | `tests/adversarial/test_phase_picking_content_sdd.py::test_adversarial_phase_picking_content` |
| PPC-005 | Break bilingual equation rendering, remove a citation/ref, change diagram theme-token ownership or remove the explicit assumptions/failure callout; require source and rendered EN/ES/theme checks to fail. | `tests/adversarial/test_phase_picking_content_sdd.py::test_adversarial_phase_picking_content` |
| PPC-006 | Add an inference control, fabricated trace/metric, or trained/deployed claim while model weights, cleared traces and parity evidence are absent; require the non-operation contract and rendered status assertion to fail. | `tests/adversarial/test_phase_picking_content_sdd.py::test_adversarial_phase_picking_content` |
| PPC-007 | Remove the wiki index/source links or stage a route, global style, numerical engine or unrelated backend change in this content-only slice; require source-link and staged-path checks to fail. | `tests/adversarial/test_phase_picking_content_sdd.py::test_adversarial_phase_picking_content` |

## Release boundary

M08/M13 are currently method teaching content. These checks do not certify waveform ingestion, phase-picking inference, model training, rights-cleared trace access, or browser/backend parity. Those remain separate implementation and release gates.

## Executed acceptance

`tests/adversarial/test_phase_picking_content_sdd.py` passed. Its source suite passed 7 tests; the frontend production build completed; the rendered QA report recorded 32 checks with zero errors across both routes, methods, locales, themes and viewports. Screenshots and `report.json` are retained locally under ignored `frontend/node_modules/.phase-picking-qa/`. The build reports a chunk-size warning for the 581 kB Workbench module; it does not change the content acceptance result and remains a separate performance concern. The repository-wide SDD check still reports 24 other feature folders without requirement rows.
