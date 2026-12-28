"""Check that bounded gate receipts cannot certify unrelated pytest output."""

import importlib.util
from pathlib import Path
import unittest
from xml.etree.ElementTree import Element

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("record_pytest_gate", ROOT / "scripts/record_pytest_gate.py")
RECORDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RECORDER)


class TestGateIdentity(unittest.TestCase):
    def test_exact_and_parametrized_cases(self):
        gate = "tests/data/test_example.py::test_case"
        cases = [Element("testcase", classname="tests.data.test_example", name=name)
                 for name in ("test_case[a]", "test_case[b]")]
        RECORDER.verify_cases(cases, gate)
        RECORDER.verify_cases([Element("testcase", classname="tests.data.test_example", name="test_case")], gate)

    def test_wrong_node_duplicate_and_non_success_are_refused(self):
        gate = "tests/data/test_example.py::test_case"
        valid = Element("testcase", classname="tests.data.test_example", name="test_case")
        wrong = Element("testcase", classname="tests.data.test_other", name="test_case")
        skipped = Element("testcase", classname="tests.data.test_example", name="test_case")
        from xml.etree.ElementTree import SubElement
        SubElement(skipped, "skipped")
        for cases in ([], [wrong], [valid, valid], [skipped]):
            with self.assertRaises(ValueError):
                RECORDER.verify_cases(cases, gate)

    def test_class_method(self):
        RECORDER.verify_cases([Element("testcase", classname="tests.test_example.TestGroup", name="test_case[x]")],
                              "tests/test_example.py::TestGroup::test_case")
