#!/usr/bin/env python3
"""Nakushi LLM stage evaluator runner (ADR-006, phase 2). Standard library only.

Judges the `llm` criteria of one incubation with a separate, tool-less Claude
session and writes a verdict that nakushi_verify.py consumes. The evaluator sees
only the evidence files named by each criterion, inlined into the prompt; it has
no tools, no project/user settings, and runs in an empty working directory.

Usage:
  python3 scripts/verify/run_evaluator.py incubations/<name> [--out verdict.json] [--gates S00,S10] [--verify]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nakushi_verify as nv  # noqa: E402

PROMPT_FILE = nv.REPO_ROOT / "prompts" / "nakushi-evaluator.md"
DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_EFFORT = "high"
CALL_TIMEOUT_S = 600


def load_prompt() -> tuple[str, str]:
    text = PROMPT_FILE.read_text(encoding="utf-8")
    m = re.match(r"PROMPT_VERSION:\s*(\S+)\s*\n", text)
    if not m:
        raise SystemExit(f"{PROMPT_FILE} must start with 'PROMPT_VERSION: <id>'")
    return m.group(1), text[m.end():].strip()


def build_request(inc: Path, criteria: dict, gates: set[str] | None = None):
    """Select llm criteria whose evidence exists; return (items, files, user_message)."""
    items, files = [], {}
    for c in criteria["criteria"]:
        if c["kind"] != "llm" or (gates and c["gate"] not in gates):
            continue
        paths = sorted({p for pat in c["evidence"] for p in inc.glob(pat) if p.is_file()})
        if not paths:
            continue  # nothing to judge yet; the verifier keeps it pending
        rels = [p.relative_to(inc).as_posix() for p in paths]
        for p, rel in zip(paths, rels):
            files[rel] = nv.read(p)  # same comment-stripped text the quote check uses
        items.append({"id": c["id"], "question": c["question"], "pass_if": c["pass_if"],
                      "fail_if": c.get("fail_if", ""), "evidence": rels})
    if not items:
        return items, files, ""
    blocks = "\n\n".join(f'<file path="{rel}">\n{body}\n</file>' for rel, body in sorted(files.items()))
    message = (f"{blocks}\n\n<criteria>\n{json.dumps(items, ensure_ascii=False, indent=2)}\n</criteria>\n\n"
               "Judge every criterion above.")
    return items, files, message


def verdict_schema(ids: list[str]) -> dict:
    quote = {"type": "object", "additionalProperties": False, "required": ["file", "text"],
             "properties": {"file": {"type": "string"}, "text": {"type": "string"}}}
    item = {"type": "object", "additionalProperties": False, "required": ["id", "result", "quotes", "reason"],
            "properties": {"id": {"type": "string", "enum": ids},
                           "result": {"type": "string", "enum": ["pass", "fail"]},
                           "quotes": {"type": "array", "items": quote},
                           "reason": {"type": "string"}}}
    return {"type": "object", "additionalProperties": False, "required": ["criteria"],
            "properties": {"criteria": {"type": "array", "items": item}}}


def call_claude(system: str, message: str, schema: dict, model: str, effort: str, budget_usd: float) -> dict:
    cmd = ["claude", "-p", "--model", model, "--effort", effort,
           "--tools", "", "--setting-sources", "", "--strict-mcp-config",
           "--no-session-persistence", "--output-format", "json",
           "--max-budget-usd", str(budget_usd),
           "--system-prompt", system, "--json-schema", json.dumps(schema)]
    with tempfile.TemporaryDirectory() as empty_cwd:
        proc = subprocess.run(cmd, input=message, capture_output=True, text=True,
                              cwd=empty_cwd, timeout=CALL_TIMEOUT_S)
    try:
        envelope = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude returned non-JSON (exit {proc.returncode}): {proc.stderr[-500:]}")
    if envelope.get("is_error") or "structured_output" not in envelope:
        raise RuntimeError(f"evaluator failed: {envelope.get('subtype')} {str(envelope.get('result'))[:300]}")
    return envelope


def evaluate(inc: Path, criteria: dict, gates: set[str] | None = None, model: str = DEFAULT_MODEL,
             effort: str = DEFAULT_EFFORT, budget_usd: float = 2.0) -> dict:
    prompt_version, system = load_prompt()
    items, files, message = build_request(inc, criteria, gates)
    meta = {"model": model, "effort": effort, "prompt_version": prompt_version,
            "criteria_version": criteria.get("version"), "evidence_files": sorted(files)}
    if not items:
        return {"evaluator": {**meta, "cost_usd": 0.0}, "criteria": []}
    envelope = call_claude(system, message, verdict_schema([i["id"] for i in items]), model, effort, budget_usd)
    meta["cost_usd"] = envelope.get("total_cost_usd")
    return {"evaluator": meta, "criteria": envelope["structured_output"]["criteria"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("incubation", type=Path)
    ap.add_argument("--out", type=Path, help="write verdict JSON here (default: stdout)")
    ap.add_argument("--gates", help="comma-separated gates to judge, e.g. S00,S10 (default: all)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--effort", default=DEFAULT_EFFORT)
    ap.add_argument("--verify", action="store_true", help="print the verifier report with this verdict merged")
    args = ap.parse_args(argv)

    if not args.incubation.is_dir():
        print(f"not a directory: {args.incubation}", file=sys.stderr)
        return 2
    criteria = json.loads(nv.DEFAULT_CRITERIA.read_text(encoding="utf-8"))
    gates = set(args.gates.split(",")) if args.gates else None
    verdict = evaluate(args.incubation, criteria, gates, args.model, args.effort)
    text = json.dumps(verdict, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    elif not args.verify:
        print(text)
    if args.verify:
        print(nv.render(nv.verify(args.incubation, criteria, verdict)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
