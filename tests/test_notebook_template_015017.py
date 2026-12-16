"""Regression checks for the CAOS Product Template 0.15.017 notebook rules."""

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_notebooks.py"
SPEC = importlib.util.spec_from_file_location("product_notebooks_template_015017", SCRIPT)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


def test_adversarial_decoded_source_control_hidden_by_notebook_json() -> None:
    forbidden = [*range(0x20), 0x7F]
    allowed = {0x09, 0x0A, 0x0D}
    for codepoint in (value for value in forbidden if value not in allowed):
        cells = [{"source": ["LaTeX command ", chr(codepoint), " corrupted"]}]
        findings = CHECK.decoded_source_control_findings("notebooks/en/01-topic/01-case.ipynb", cells)
        assert findings == [
            f"notebooks/en/01-topic/01-case.ipynb: source: cell 1 contains disallowed decoded control U+{codepoint:04X}"
        ]


def test_decoded_source_allows_notebook_line_endings_and_indentation() -> None:
    cells = [{"source": ["\tindented\nnext\rline"]}]

    assert CHECK.decoded_source_control_findings("case.ipynb", cells) == []


def test_level_three_can_name_a_published_classical_comparison() -> None:
    assert CHECK.published_method_metadata_findings(
        "notebooks/en/01-topic/03-comparison.ipynb", 3, ["M-CLASSIC"], {"M-CLASSIC": "classical"}
    ) == []


def test_adversarial_level_three_method_metadata() -> None:
    ladder = {"M-CLASSIC": "classical", "M-SOTA": "sota", "BS-1": "beyond"}
    cases = [
        (3, [], "lists the published methods"),
        (3, ["UNKNOWN"], "not a published method"),
        (3, ["BS-1"], "not a published method"),
        (2, ["M-CLASSIC"], "only a level 3 notebook"),
    ]
    for level, methods, message in cases:
        findings = CHECK.published_method_metadata_findings(
            "notebooks/en/01-topic/03-comparison.ipynb", level, methods, ladder
        )
        assert any(message in finding for finding in findings), (level, methods, findings)


def test_level_three_requires_named_published_method_metadata() -> None:
    findings = CHECK.published_method_metadata_findings("case.ipynb", 3, [], {"M-CLASSIC": "classical"})

    assert len(findings) == 1
    assert "lists the published methods" in findings[0]
