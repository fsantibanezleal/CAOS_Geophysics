"""Regression checks for the CAOS Product Template 0.15.017 executive contract."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_sdd.py"
SPEC = importlib.util.spec_from_file_location("product_sdd_template_015017", SCRIPT)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)
CHECK.ROOT = ROOT
EXECUTIVE = json.loads((ROOT / "content" / "executive.json").read_text(encoding="utf-8"))


def test_installed_shell_contract_is_exactly_schema_2_1() -> None:
    schema_path = ROOT / CHECK.EXEC_SCHEMA
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert CHECK.EXEC_SCHEMA_VERSION == "2.1.0"
    assert schema["title"] == "CAOS executive view data, version 2.1.0"
    assert CHECK.schema_findings(copy.deepcopy(EXECUTIVE)) == []


def test_unquantified_causes_are_not_counted_as_zero_weight() -> None:
    data = copy.deepcopy(EXECUTIVE)
    cause = data["pain"]["causes"][0]
    cause["weight"] = None
    cause["weight_note"] = {
        "en": "The available evidence identifies this cause but does not support a defensible contribution estimate.",
        "es": "La evidencia disponible identifica esta causa, pero no respalda una estimación defendible de su contribución.",
    }

    assert CHECK.schema_findings(data) == []
    assert not any("weight_note" in finding or "weights add" in finding for finding in CHECK.rules_findings(data))


def test_unquantified_cause_notes_remain_bilingual_and_measured() -> None:
    data = copy.deepcopy(EXECUTIVE)
    cause = data["pain"]["causes"][0]
    cause["weight"] = None
    cause["weight_note"] = {"en": "Unknown.", "es": "Sin medir."}

    findings = CHECK.rules_findings(data)

    assert any("pain.causes[0].weight_note.en" in finding for finding in findings)
    assert any("pain.causes[0].weight_note.es" in finding for finding in findings)
