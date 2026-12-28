"""Check that the report inventory covers the frozen catalog without omissions."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "manuscripts/inverse-earth-studio-report-0.04.003"
spec = importlib.util.spec_from_file_location("case_inventory", REPORT / "build_case_inventory.py")
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


class ReportInventoryTest(unittest.TestCase):
    def test_generated_inventory_matches_every_catalog_result(self):
        catalog = json.loads(inventory.CATALOG.read_bytes())
        rows = sum(len(v["methods"]) for c in catalog["cases"] for v in c["variants"])
        generated = inventory.render()
        self.assertEqual(generated.count(r"\multicolumn{6}{l}"), rows)
        self.assertEqual(generated, (REPORT / "generated/case-inventory.tex").read_text(encoding="utf8"))

    def test_selected_metrics_exist_for_all_methods(self):
        catalog = json.loads(inventory.CATALOG.read_bytes())
        for case in catalog["cases"]:
            for variant in case["variants"]:
                for name, result in variant["methods"].items():
                    key, value = inventory.metric(case["family"], name, result["metrics"])
                    self.assertIsNotNone(value, (case["id"], variant["id"], name, key))


if __name__ == "__main__":
    unittest.main()
