#!/usr/bin/env python3
"""Tests for the deterministic layer of nakushi_verify (ADR-006, phase 1).

Run: python3 -m unittest discover -s scripts/verify -v

Fixture `expected.json` files also carry `llm` expectations; those are the
answer key for the phase-2 LLM evaluator and are not asserted here.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nakushi_verify as nv  # noqa: E402

REPO = nv.REPO_ROOT
FIXTURES = REPO / "ops" / "verification" / "fixtures"
CRITERIA = json.loads(nv.DEFAULT_CRITERIA.read_text(encoding="utf-8"))
CRIT_BY_ID = {c["id"]: c for c in CRITERIA["criteria"]}


def run(inc, verdict=None):
    report = nv.verify(inc, CRITERIA, verdict, offline=True)
    return report, {r["id"]: r for r in report["results"]}


class CriteriaFileTest(unittest.TestCase):
    def test_ids_unique_and_wellformed(self):
        ids = [c["id"] for c in CRITERIA["criteria"]]
        self.assertEqual(len(ids), len(set(ids)))
        stages = {s["id"] for s in CRITERIA["stages"]}
        for c in CRITERIA["criteria"]:
            self.assertIn(c["gate"], stages, c["id"])
            self.assertTrue(c["id"].startswith(c["gate"] + "."), c["id"])
            if c["kind"] == "llm":
                for key in ("question", "pass_if", "evidence"):
                    self.assertIn(key, c, c["id"])
            else:
                self.assertIn(c["check"]["type"], nv.CHECKS, c["id"])

    def test_every_criterion_covered_by_some_fixture(self):
        covered = set()
        for exp in FIXTURES.glob("*/expected.json"):
            data = json.loads(exp.read_text(encoding="utf-8"))
            covered |= set(data.get("auto", {})) | set(data.get("llm", {}))
        uncovered = sorted(set(CRIT_BY_ID) - covered)
        # External/llm criteria of later stages are covered in phase 2; keep this list shrinking.
        allowed = {"S30.slice-one-flow", "S30.issues-exist", "S30.issues-map-plan",
                   "S40.validation-executed"}
        self.assertFalse(set(uncovered) - allowed, f"uncovered: {uncovered}")


class FixtureTest(unittest.TestCase):
    def test_fixtures(self):
        cases = sorted(FIXTURES.glob("*/expected.json"))
        self.assertTrue(cases, "no fixtures found")
        for exp_path in cases:
            name = exp_path.parent.name
            with self.subTest(fixture=name):
                expected = json.loads(exp_path.read_text(encoding="utf-8"))
                for cid in list(expected.get("auto", {})) + list(expected.get("llm", {})):
                    self.assertIn(cid, CRIT_BY_ID, f"{name}: unknown criterion {cid}")
                report, results = run(exp_path.parent / "incubation")
                for cid, want in expected.get("auto", {}).items():
                    got = results[cid]
                    self.assertEqual(got["result"], want, f"{name} {cid}: {got['detail']}")
                if "current_stage_offline" in expected:
                    self.assertEqual(report["current_stage"], expected["current_stage_offline"], name)


class TemplateTest(unittest.TestCase):
    """The scaffold an init script copies must never satisfy a gate by presence alone."""

    def test_template_fails_first_gate(self):
        report, results = run(REPO / "incubations" / "_template")
        self.assertEqual(report["current_stage"], "S00")
        self.assertEqual(results["S00.problem-filled"]["result"], nv.FAIL)
        self.assertEqual(results["S40.decision-recorded"]["result"], nv.FAIL)


class LlmVerdictTest(unittest.TestCase):
    INC = FIXTURES / "s00-good" / "incubation"
    QUOTE = "4주 동안 테스터 10명 중 6명 이상이 책을 사기 전에 주 1회 이상 장서 조회를 한다."

    def verdict(self, **item):
        base = {"id": "S00.success-provable", "result": "pass", "reason": "threshold + time box"}
        base.update(item)
        return {"evaluator": {"model": "test", "prompt_version": "test"}, "criteria": [base]}

    def test_valid_quote_passes_gate(self):
        v = self.verdict(quotes=[{"file": "problem.md", "text": self.QUOTE}])
        report, results = run(self.INC, v)
        self.assertEqual(results["S00.success-provable"]["result"], nv.PASS)
        self.assertEqual(report["gates"]["S00"], nv.PASS)
        self.assertEqual(report["current_stage"], "S10")

    def test_whitespace_differences_tolerated(self):
        v = self.verdict(quotes=[{"file": "problem.md", "text": self.QUOTE.replace(" ", "  \n ")}])
        _, results = run(self.INC, v)
        self.assertEqual(results["S00.success-provable"]["result"], nv.PASS)

    def test_hallucinated_quote_rejected(self):
        v = self.verdict(quotes=[{"file": "problem.md", "text": "테스터 100명 중 90명이 매일 조회한다."}])
        report, results = run(self.INC, v)
        self.assertEqual(results["S00.success-provable"]["result"], nv.FAIL)
        self.assertIn("not found", results["S00.success-provable"]["detail"])
        self.assertEqual(report["current_stage"], "S00")

    def test_quote_outside_evidence_rejected(self):
        v = self.verdict(quotes=[{"file": "mvp-scope.md", "text": self.QUOTE}])
        _, results = run(self.INC, v)
        self.assertIn("non-evidence", results["S00.success-provable"]["detail"])

    def test_pass_without_quote_rejected(self):
        _, results = run(self.INC, self.verdict())
        self.assertEqual(results["S00.success-provable"]["result"], nv.FAIL)

    def test_trivial_quote_rejected(self):
        _, results = run(self.INC, self.verdict(quotes=[{"file": "problem.md", "text": "- 4"}]))
        self.assertIn("too short", results["S00.success-provable"]["detail"])

    def test_llm_cannot_override_auto_criteria(self):
        v = {"criteria": [{"id": "S10.files", "result": "pass", "quotes": []}]}
        _, results = run(self.INC, v)
        self.assertEqual(results["S10.files"]["result"], nv.FAIL)

    def test_fail_needs_no_quote(self):
        _, results = run(self.INC, self.verdict(result="fail"))
        self.assertEqual(results["S00.success-provable"]["result"], nv.FAIL)


class StageDerivationTest(unittest.TestCase):
    def test_all_gates_passed_reads_decision(self):
        crit = {"stages": CRITERIA["stages"], "criteria": [CRIT_BY_ID["S40.decision-recorded"]]}
        inc = FIXTURES / "s40-hold" / "incubation"
        self.assertEqual(nv.verify(inc, crit, offline=True)["current_stage"], "HOLD")


if __name__ == "__main__":
    unittest.main()
