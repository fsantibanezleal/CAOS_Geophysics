"""Regression checks for the CAOS Product Template 0.15.017 notebook rules."""

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_notebooks.py"
SPEC = importlib.util.spec_from_file_location("product_notebooks_template_015017", SCRIPT)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


def test_decoded_source_rejects_control_hidden_by_notebook_json() -> None:
    cells = [{"source": ["LaTeX command ", chr(0x0B), " corrupted"]}]

    findings = CHECK.decoded_source_control_findings("notebooks/en/01-topic/01-case.ipynb", cells)

    assert findings == [
        "notebooks/en/01-topic/01-case.ipynb: source: cell 1 contains disallowed decoded control U+000B"
    ]


def test_decoded_source_allows_notebook_line_endings_and_indentation() -> None:
    cells = [{"source": ["\tindented\nnext\rline"]}]

    assert CHECK.decoded_source_control_findings("case.ipynb", cells) == []


def test_level_three_can_name_a_published_classical_comparison() -> None:
    assert CHECK.published_method_metadata_findings(
        "notebooks/en/01-topic/03-comparison.ipynb", 3, ["M-CLASSIC"], {"M-CLASSIC": "classical"}
    ) == []


def test_level_three_cannot_name_a_proposed_method_as_published_comparison() -> None:
    findings = CHECK.published_method_metadata_findings(
        "notebooks/en/01-topic/03-comparison.ipynb", 3, ["BS-1"], {"BS-1": "beyond"}
    )

    assert len(findings) == 1
    assert "not a published method" in findings[0]


def test_level_three_requires_named_published_method_metadata() -> None:
    findings = CHECK.published_method_metadata_findings("case.ipynb", 3, [], {"M-CLASSIC": "classical"})

    assert len(findings) == 1
    assert "lists the published methods" in findings[0]
