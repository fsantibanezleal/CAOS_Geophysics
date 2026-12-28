# Local manuscript publication candidates

From the product checkout, with XeLaTeX and `pdftotext` on PATH, run

```powershell
python -B scripts/prepare_manuscript_publication.py --manage-root D:/_Repos/_Web_Projects/_CAOS_MANAGE --output E:/_Temp/geophysics-publication-new
```

The output directory must be new and outside the checkout. Each document has a
`record/main.pdf` containing the sole candidate deposit file, a separate
`meta.json` in the format consumed by CAOS_MANAGE's `publish_revision.py`, and
an input/output hash receipt in `local-receipt.json` at the output root. The
`_build` directories contain local LaTeX intermediates and are not deposit
files. The command runs the documented depth and voice checks and the pure
PDF-only file-set check. It does not contact Zenodo, reserve identifiers,
publish, or certify scientific review. The manuscript's DOI fields remain
unassigned until a real identifier is supplied by the publication workflow.

The tracked PDFs are historical artifacts. Use the freshly built candidate
PDFs for inspection. Review the scientific content against the current SDD
and evidence before any publication. A passing structural check is not the
independent content review required by the manuscript content bar.
