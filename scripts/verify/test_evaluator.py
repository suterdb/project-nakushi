#!/usr/bin/env python3
"""Offline tests for run_evaluator request building (no LLM calls)."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nakushi_verify as nv  # noqa: E402
import run_evaluator as rev  # noqa: E402

CRITERIA = json.loads(nv.DEFAULT_CRITERIA.read_text(encoding="utf-8"))
FIXTURES = nv.REPO_ROOT / "ops" / "verification" / "fixtures"


class BuildRequestTest(unittest.TestCase):
    def test_answer_key_never_reaches_evaluator(self):
        for exp in FIXTURES.glob("*/expected.json"):
            _, files, message = rev.build_request(exp.parent / "incubation", CRITERIA)
            with self.subTest(fixture=exp.parent.name):
                self.assertNotIn("expected.json", files)
                self.assertNotIn('"_why"', message)

    def test_only_llm_criteria_with_evidence(self):
        items, files, _ = rev.build_request(FIXTURES / "s00-good" / "incubation", CRITERIA)
        self.assertEqual([i["id"] for i in items], ["S00.success-provable"])
        self.assertEqual(sorted(files), ["problem.md"])

    def test_gate_filter(self):
        inc = FIXTURES / "s20-missing-rollback" / "incubation"
        items, _, _ = rev.build_request(inc, CRITERIA, gates={"S20"})
        self.assertEqual({i["id"] for i in items},
                         {"S20.stack-explicit", "S20.rollback-actionable", "S20.deploy-plan"})

    def test_glob_evidence_expanded_to_paths(self):
        inc = FIXTURES / "s20-missing-rollback" / "incubation"
        items, _, _ = rev.build_request(inc, CRITERIA, gates={"S20"})
        rollback = next(i for i in items if i["id"] == "S20.rollback-actionable")
        self.assertEqual(len(rollback["evidence"]), 3)
        self.assertTrue(all(p.startswith("decisions/ADR-") for p in rollback["evidence"]))

    def test_nothing_to_judge(self):
        items, _, message = rev.build_request(FIXTURES / "s40-hold" / "incubation", CRITERIA)
        self.assertEqual(items, [])
        self.assertEqual(message, "")

    def test_schema_restricts_ids(self):
        schema = rev.verdict_schema(["S00.success-provable"])
        item = schema["properties"]["criteria"]["items"]
        self.assertEqual(item["properties"]["id"]["enum"], ["S00.success-provable"])
        self.assertEqual(item["properties"]["result"]["enum"], ["pass", "fail"])

    def test_prompt_versioned(self):
        version, body = rev.load_prompt()
        self.assertRegex(version, r"^evaluator-v\d+$")
        self.assertNotIn("PROMPT_VERSION", body)


if __name__ == "__main__":
    unittest.main()
