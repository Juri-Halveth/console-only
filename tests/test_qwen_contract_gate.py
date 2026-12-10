"""Receipt gates must reject incomplete tests without needing a model or NOVA."""
import copy
import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / "tools/qwen/check_contract.py"
SPEC = importlib.util.spec_from_file_location("qwen_contract_gate", PATH)
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


class ContractGateTests(unittest.TestCase):
    def setUp(self):
        self.names = gate.PUBLIC_SKIPS | {"__main__.SyncTests.test_bound_core_cases"}
        self.complete = {"schema": "halveth.nova.self-test.v1", "adapter_version": "test",
                         "tests_run": len(self.names), "failures": 0, "errors": 0,
                         "skipped": [], "complete": True, "success": True, "required_complete": True}

    def public(self):
        value = copy.deepcopy(self.complete)
        value.update(complete=False, required_complete=False,
                     skipped=[{"test": name, "reason": "private archive omitted"}
                              for name in sorted(gate.PUBLIC_SKIPS)])
        return value

    def test_complete_local_receipt_is_distinct_from_public_gaps(self):
        self.assertEqual(gate.validate_result(self.complete, self.names, "full"), [])
        self.assertEqual(set(gate.validate_result(self.public(), self.names, "public")), gate.PUBLIC_SKIPS)

    def test_full_mode_rejects_archive_gap(self):
        value = self.public()
        value["required_complete"] = True
        with self.assertRaises(ValueError):
            gate.validate_result(value, self.names, "full")

    def test_public_mode_rejects_skipped_original_core_test(self):
        value = self.public()
        value["skipped"].append({"test": "__main__.SyncTests.test_bound_core_cases", "reason": "missing core"})
        with self.assertRaises(ValueError):
            gate.validate_result(value, self.names, "public")

    def test_duplicate_skip_is_not_counted_as_another_test(self):
        value = self.public()
        value["skipped"].append(value["skipped"][0])
        with self.assertRaises(ValueError):
            gate.validate_result(value, self.names, "public")

    def test_failure_or_error_prevents_success(self):
        for field in ("failures", "errors"):
            value = copy.deepcopy(self.complete)
            value[field] = 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                gate.validate_result(value, self.names, "full")

    def test_false_complete_or_wrong_mode_cannot_hide_gaps(self):
        value = self.public()
        value["complete"] = True
        with self.assertRaises(ValueError):
            gate.validate_result(value, self.names, "public")
        with self.assertRaises(ValueError):
            gate.validate_result(self.complete, self.names, "public")

    def test_missing_tests_and_boolean_counts_are_rejected(self):
        for count in (len(self.names) - 1, True):
            value = copy.deepcopy(self.complete)
            value["tests_run"] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                gate.validate_result(value, self.names, "full")

    def test_duplicate_json_and_nonfinite_numbers_are_rejected(self):
        for raw in ('{"a":1,"a":2}', '{"n":NaN}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                gate.strict_json(raw)


if __name__ == "__main__":
    unittest.main()
