#!/usr/bin/env python3
"""Measure the LLM evaluator against fixture answer keys (ADR-006, phase 2).

For every fixture with `llm` expectations, runs the evaluator on `incubation/`
only (the answer key is never shown), applies the verifier's quote check, and
compares the accepted result with `expected.json`. Writes a run record under
ops/verification/eval-runs/.

Usage:
  python3 scripts/verify/eval_evaluator.py [--repeat 2] [--fixtures s00-good,s10-good]
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nakushi_verify as nv  # noqa: E402
import run_evaluator as rev  # noqa: E402

FIXTURES = nv.REPO_ROOT / "ops" / "verification" / "fixtures"
RUNS_DIR = nv.REPO_ROOT / "ops" / "verification" / "eval-runs"


def run_case(name: str, criteria: dict, model: str, effort: str, attempt: int) -> dict:
    fixture = FIXTURES / name
    expected = json.loads((fixture / "expected.json").read_text(encoding="utf-8"))["llm"]
    inc = fixture / "incubation"
    verdict = rev.evaluate(inc, criteria, model=model, effort=effort)
    by_id = {c["id"]: c for c in criteria["criteria"]}
    raw = {i["id"]: i for i in verdict["criteria"]}
    rows = []
    for cid, want in expected.items():
        item = raw.get(cid)
        if item is None:
            rows.append({"criterion": cid, "expected": want, "raw": None, "accepted": "pending",
                         "detail": "not judged (no evidence or omitted)"})
            continue
        accepted, detail = nv.validate_llm_item(inc, by_id[cid], item)
        rows.append({"criterion": cid, "expected": want, "raw": item["result"], "accepted": accepted,
                     "detail": detail, "quotes": item.get("quotes", [])})
    return {"fixture": name, "attempt": attempt, "cost_usd": verdict["evaluator"].get("cost_usd") or 0.0,
            "rows": rows}


def summarize(results: list[dict]) -> dict:
    rows = [r for res in results for r in res["rows"]]
    correct = sum(r["accepted"] == r["expected"] for r in rows)
    return {
        "judgments": len(rows),
        "correct": correct,
        "accuracy": round(correct / len(rows), 3) if rows else None,
        "false_pass": sum(r["expected"] == "fail" and r["accepted"] == "pass" for r in rows),
        "false_fail": sum(r["expected"] == "pass" and r["accepted"] == "fail" for r in rows),
        "quote_rejections": sum(r["raw"] == "pass" and r["accepted"] == "fail" for r in rows),
        "not_judged": sum(r["accepted"] == "pending" for r in rows),
        "cost_usd": round(sum(res["cost_usd"] for res in results), 4),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repeat", type=int, default=1, help="runs per fixture, to measure stability")
    ap.add_argument("--fixtures", help="comma-separated fixture names (default: all with llm expectations)")
    ap.add_argument("--model", default=rev.DEFAULT_MODEL)
    ap.add_argument("--effort", default=rev.DEFAULT_EFFORT)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args(argv)

    criteria = json.loads(nv.DEFAULT_CRITERIA.read_text(encoding="utf-8"))
    names = args.fixtures.split(",") if args.fixtures else sorted(
        p.parent.name for p in FIXTURES.glob("*/expected.json")
        if json.loads(p.read_text(encoding="utf-8")).get("llm"))
    jobs = [(n, a) for n in names for a in range(1, args.repeat + 1)]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda j: run_case(j[0], criteria, args.model, args.effort, j[1]), jobs))

    for res in results:
        for r in res["rows"]:
            mark = "✅" if r["accepted"] == r["expected"] else "❌"
            print(f"{mark} {res['fixture']}#{res['attempt']} {r['criterion']}: expected {r['expected']}, "
                  f"raw {r['raw']}, accepted {r['accepted']} — {r['detail']}")
    summary = summarize(results)
    print(json.dumps(summary, indent=2))

    prompt_version, _ = rev.load_prompt()
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H%M%S")
    scope = "all" if not args.fixtures else "subset"
    out = RUNS_DIR / f"{stamp}-{args.model}-{args.effort}-{prompt_version}-{scope}.json"
    out.write_text(json.dumps({"date": stamp, "model": args.model, "effort": args.effort,
                               "prompt_version": prompt_version, "criteria_version": criteria.get("version"),
                               "repeat": args.repeat, "summary": summary, "results": results},
                              ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"run record: {out.relative_to(nv.REPO_ROOT)}")
    return 0 if summary["false_pass"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
