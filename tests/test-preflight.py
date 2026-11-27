"""Offline checks of the optional checker. Run with python3 -I tests/test-preflight.py."""

import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/preflight.py"
EXAMPLES = re.findall(r"```json\n(.*?)\n```", (ROOT / "references/continuity.md").read_text(),
                      flags=re.DOTALL)


class PreflightTest(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.directory = Path(sandbox.name)
        self.contract_file = self.directory / "contract.json"
        self.checkpoint_file = self.directory / "checkpoint.json"
        self.contract, self.checkpoint = map(json.loads, EXAMPLES)
        self.freeze_contract()
        self.write_checkpoint()

    def freeze_contract(self):
        raw = (json.dumps(self.contract) + "\n").encode()
        self.contract_file.write_bytes(raw)
        self.checkpoint["contract_sha256"] = hashlib.sha256(raw).hexdigest()

    def write_checkpoint(self):
        self.checkpoint_file.write_text(json.dumps(self.checkpoint), encoding="utf-8")

    def run_checker(self, include_checkpoint=True):
        paths = [self.contract_file]
        if include_checkpoint:
            paths.append(self.checkpoint_file)
        return subprocess.run([sys.executable, "-I", CHECKER, *paths], cwd=self.directory,
                              capture_output=True, text=True, check=False)

    def assert_rejected(self, diagnostic):
        result = self.run_checker()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn(diagnostic, result.stderr)
        return result.stderr

    def test_frozen_example_at_declaration_and_resume(self):
        expected = self.checkpoint["contract_sha256"]
        for resume in (False, True):
            with self.subTest(resume=resume):
                result = self.run_checker(resume)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)
        self.assertEqual(json.loads(self.contract_file.read_bytes()), self.contract)
        self.assertEqual(json.loads(self.checkpoint_file.read_bytes()), self.checkpoint)

    def test_changed_contract_invalidates_exact_digest(self):
        self.contract["commands"][1]["timeout_s"] += 1
        self.contract_file.write_text(json.dumps(self.contract), encoding="utf-8")
        self.assert_rejected("contract digest mismatch")

    def test_pin_drift(self):
        for field in ("baseline", "evaluator", "fixtures", "environment"):
            with self.subTest(field=field):
                original = self.checkpoint[field]
                self.checkpoint[field] = "changed value"
                self.write_checkpoint()
                self.assert_rejected(f"{field} mismatch")
                self.checkpoint[field] = original

    def test_invalid_commands(self):
        original = copy.deepcopy(self.contract["commands"])
        cases = [
            ({"id": original[0]["id"]}, "unique ID"),
            ({"argv": "python3 bench.py"}, ".argv"),
            ({"cwd": "../unrelated"}, ".cwd"),
            ({"timeout_s": True}, ".timeout_s"),
            ({"timeout_s": self.contract["budget_s"] + 1}, ".timeout_s"),
        ]
        for changes, diagnostic in cases:
            with self.subTest(changes=changes):
                self.contract["commands"] = copy.deepcopy(original)
                self.contract["commands"][1].update(changes)
                self.freeze_contract()
                self.write_checkpoint()
                self.assert_rejected(diagnostic)

        self.contract["commands"] = original[:1]
        self.freeze_contract()
        self.write_checkpoint()
        self.assert_rejected("include a full check")

    def test_checkpoint_requires_next_action_candidate_and_budget(self):
        original = self.checkpoint.copy()
        cases = [
            ("phase", "running", ".phase"),
            ("remaining_s", -1, ".remaining_s"),
            ("remaining_s", self.contract["budget_s"] + 1, ".remaining_s"),
            ("candidate", None, "needs a candidate revision"),
            ("next", "", ".next"),
        ]
        for field, value, diagnostic in cases:
            with self.subTest(field=field, value=value):
                self.checkpoint = {**original, field: value}
                self.write_checkpoint()
                self.assert_rejected(diagnostic)

        self.checkpoint = {**original, "phase": "build", "candidate": None}
        self.write_checkpoint()
        self.assertEqual(self.run_checker().returncode, 0)

    def test_malformed_and_duplicate_json_do_not_echo_input(self):
        for data in ('{"marker-value":', '{"marker-value": 1, "marker-value": 2}'):
            with self.subTest(data=data):
                self.checkpoint_file.write_text(data, encoding="utf-8")
                error = self.assert_rejected("checkpoint must be a readable, unambiguous JSON object")
                self.assertNotIn("marker-value", error)

    def test_declared_commands_are_never_run(self):
        self.contract["commands"][0]["argv"] = [
            sys.executable, "-c", "from pathlib import Path; Path('ran').touch()",
        ]
        self.freeze_contract()
        self.write_checkpoint()
        self.assertEqual(self.run_checker().returncode, 0)
        self.assertFalse((self.directory / "ran").exists())


if __name__ == "__main__":
    unittest.main()
