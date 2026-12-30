#!/usr/bin/env python3
"""Nakushi stage verifier (ADR-006, phase 1). Standard library only.

Runs the deterministic layer (auto / record / external criteria) against one
incubation directory, optionally merges an LLM evaluator verdict after checking
that every quoted line really exists, and derives the current stage.

Usage:
  python3 scripts/verify/nakushi_verify.py incubations/<name> [--llm-verdict FILE] [--offline] [--json]

LLM verdict format (produced by the evaluator in phase 2):
  {"evaluator": {"model": "...", "prompt_version": "..."},
   "criteria": [{"id": "S00.success-provable", "result": "pass" | "fail",
                 "quotes": [{"file": "problem.md", "text": "verbatim line"}],
                 "reason": "..."}]}
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CRITERIA = REPO_ROOT / "ops" / "verification" / "criteria.json"
PLACEHOLDER = "<INCUBATION_NAME>"
MIN_QUOTE_CHARS = 8

PASS, FAIL, PENDING = "pass", "fail", "pending"

# --------------------------------------------------------------------------- markdown

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
TABLE_SEP_RE = re.compile(r"^\|?\s*:?-{3,}")
EMPTY_BULLET_RE = re.compile(r"(?:[-*+]|\d+[.)])(?:\s*\[[ xX]?\])?\s*(?:[A-Za-z]\d*:)?")
BULLET_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def norm(text: str) -> str:
    return re.sub(r"[\s\-_]+", " ", text.strip().lower())


def read(path: Path) -> str | None:
    if not path.is_file():
        return None
    return COMMENT_RE.sub("", path.read_text(encoding="utf-8"))


def aliases_of(entry) -> list[str]:
    return [entry] if isinstance(entry, str) else list(entry)


def find_section(text: str, aliases) -> list[str] | None:
    """Body lines of the first heading starting with any alias, including subsections."""
    wanted = [norm(a) for a in aliases_of(aliases)]
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if not m or not any(norm(m.group(2)).startswith(a) for a in wanted):
            continue
        level = len(m.group(1))
        body = []
        for nxt in lines[i + 1:]:
            m2 = HEADING_RE.match(nxt)
            if m2 and len(m2.group(1)) <= level:
                break
            body.append(nxt)
        return body
    return None


def _is_table_header(lines: list[str], i: int) -> bool:
    return i + 1 < len(lines) and bool(TABLE_SEP_RE.match(lines[i + 1].strip()))


def is_content(line: str) -> bool:
    """True if the line carries author content (not blank, hint, empty bullet, or empty row)."""
    s = line.strip()
    if not s or HEADING_RE.match(s):
        return False
    if s.startswith("(") and s.endswith(")"):
        return False  # template hint, e.g. "(Who experiences the problem?)"
    if EMPTY_BULLET_RE.fullmatch(s):
        return False  # "-", "1.", "- [ ]", "- H1:"
    if s.startswith("|"):
        if TABLE_SEP_RE.match(s):
            return False
        cells = [c.strip() for c in s.strip("|").split("|")]
        return any(c and not c.isdigit() for c in cells)
    return True


def content_lines(body: list[str]) -> list[str]:
    stripped = [l.strip() for l in body]
    return [l for i, l in enumerate(stripped)
            if not (l.startswith("|") and _is_table_header(stripped, i)) and is_content(l)]


def count_items(body: list[str]) -> tuple[int, str]:
    """Count table rows if a table exists, else subsections, else top-level list items."""
    stripped = [l.strip() for l in body]
    rows = [l for i, l in enumerate(stripped)
            if l.startswith("|") and not _is_table_header(stripped, i) and is_content(l)]
    if rows:
        return len(rows), "table rows"
    subs = [l for l in body if HEADING_RE.match(l)]
    if subs:
        return len(subs), "subsections"
    items = [l for l in body if BULLET_RE.match(l) and is_content(l)]
    return len(items), "list items"


API_RE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\b[`\s|]*`?(/[^\s`|),]+)")


def endpoints(text: str) -> set[str]:
    found = set()
    for method, path in API_RE.findall(text):
        path = re.sub(r"\{[^}]*\}", "{}", path.rstrip(".:;"))
        found.add(f"{method} {path}")
    return found


# --------------------------------------------------------------------------- checks

def _glob(inc: Path, pattern: str) -> list[Path]:
    return sorted(p for p in inc.glob(pattern) if p.is_file())


def check_files_exist(inc, c, **_):
    missing = [p for p in c["paths"] if not _glob(inc, p)]
    return (FAIL, f"missing: {', '.join(missing)}") if missing else (PASS, "all present")


def check_sections_filled(inc, c, **_):
    text = read(inc / c["file"])
    if text is None:
        return FAIL, f"{c['file']} missing"
    if PLACEHOLDER in text:
        return FAIL, f"{c['file']} still contains {PLACEHOLDER}"
    empty = []
    for entry in c["headings"]:
        body = find_section(text, entry)
        if body is None or not content_lines(body):
            empty.append(aliases_of(entry)[0] + (" (no heading)" if body is None else ""))
    return (FAIL, f"empty: {', '.join(empty)}") if empty else (PASS, "all sections filled")


def check_max_nonblank_lines(inc, c, **_):
    text = read(inc / c["file"])
    if text is None:
        return FAIL, f"{c['file']} missing"
    n = sum(1 for l in text.splitlines() if l.strip())
    return (PASS if n <= c["max"] else FAIL), f"{n} non-blank lines (max {c['max']})"


def check_count_items(inc, c, **_):
    text = read(inc / c["file"])
    if text is None:
        return FAIL, f"{c['file']} missing"
    body = find_section(text, c["heading"])
    if body is None:
        return FAIL, f"no heading matching {aliases_of(c['heading'])}"
    n, unit = count_items(body)
    lo, hi = c.get("min", 0), c.get("max")
    ok = n >= lo and (hi is None or n <= hi)
    bound = f"{lo}..{hi}" if hi is not None else f">= {lo}"
    return (PASS if ok else FAIL), f"{n} {unit} (expected {bound})"


def check_all_sections_filled(inc, c, **_):
    files = _glob(inc, c["glob"])
    if not files:
        return FAIL, f"no files match {c['glob']}"
    bad = []
    for f in files:
        body = find_section(read(f), c["heading"])
        if body is None or not content_lines(body):
            bad.append(f.name)
    return (FAIL, f"unfilled in: {', '.join(bad)}") if bad else (PASS, f"{len(files)} files ok")


def check_api_subset(inc, c, **_):
    src, tgt = read(inc / c["source"]), read(inc / c["target"])
    if src is None or tgt is None:
        return FAIL, "source or target missing"
    extra = sorted(endpoints(src) - endpoints(tgt))
    if extra:
        return FAIL, f"not in {c['target']}: {', '.join(extra)}"
    return PASS, f"{len(endpoints(src))} endpoints traced"


def check_api_count(inc, c, **_):
    text = read(inc / c["file"])
    if text is None:
        return FAIL, f"{c['file']} missing"
    n = len(endpoints(text))
    ok = c.get("min", 0) <= n <= c.get("max", n)
    return (PASS if ok else FAIL), f"{n} endpoints (expected {c.get('min', 0)}..{c.get('max')})"


def check_field_regex(inc, c, **_):
    text = read(inc / c["file"])
    if text is None:
        return FAIL, f"{c['file']} missing"
    missing = [p for p in c["patterns"] if not re.search(p, text)]
    return (FAIL, f"unmatched: {missing}") if missing else (PASS, "record well-formed")


LINK_RE = {
    "issue": re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/issues/\d+"),
    "pr": re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+"),
}


def check_links_state(inc, c, offline=False, **_):
    text = read(inc / c["file"])
    if text is None:
        return FAIL, f"{c['file']} missing"
    urls = sorted(set(LINK_RE[c["link"]].findall(text)))
    if len(urls) < c.get("min", 1):
        return FAIL, f"{len(urls)} {c['link']} links (min {c.get('min', 1)})"
    if offline:
        return PENDING, f"{len(urls)} links found; state not checked (--offline)"
    want = set(c.get("state", []))
    bad = []
    for url in urls:
        cmd = ["gh", c["link"], "view", url, "--json", "state", "-q", ".state"]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as e:
            return PENDING, f"gh unavailable: {e}"
        state = out.stdout.strip()
        if out.returncode != 0 or (want and state not in want):
            bad.append(f"{url} ({state or 'not found'})")
    hits = len(urls) - len(bad)
    if hits < c.get("min", 1):
        return FAIL, f"unresolved: {', '.join(bad)}"
    return PASS, f"{hits}/{len(urls)} links ok"


CHECKS = {
    "files_exist": check_files_exist,
    "sections_filled": check_sections_filled,
    "max_nonblank_lines": check_max_nonblank_lines,
    "count_items": check_count_items,
    "all_sections_filled": check_all_sections_filled,
    "api_subset": check_api_subset,
    "api_count": check_api_count,
    "field_regex": check_field_regex,
    "links_state": check_links_state,
}

# --------------------------------------------------------------------------- llm verdict

def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def validate_llm_item(inc: Path, crit: dict, item: dict) -> tuple[str, str]:
    """Accept an LLM result only if its quotes exist verbatim in the declared evidence."""
    result = item.get("result")
    reason = item.get("reason", "")
    if result not in (PASS, FAIL):
        return FAIL, f"invalid result {result!r}"
    if result == FAIL:
        return FAIL, reason
    quotes = item.get("quotes") or []
    if not quotes:
        return FAIL, "pass without quote (rejected)"
    for q in quotes:
        rel, text = q.get("file", ""), _collapse(q.get("text", ""))
        if not any(fnmatch.fnmatch(rel, pat) for pat in crit["evidence"]):
            return FAIL, f"quote from non-evidence file {rel!r} (rejected)"
        if len(text) < MIN_QUOTE_CHARS:
            return FAIL, f"quote too short: {text!r} (rejected)"
        source = read(inc / rel)
        if source is None or text not in _collapse(source):
            return FAIL, f"quote not found in {rel}: {text[:60]!r} (rejected)"
    return PASS, reason


# --------------------------------------------------------------------------- driver

def verify(inc: Path, criteria: dict, llm_verdict: dict | None = None, offline: bool = False) -> dict:
    llm_items = {i.get("id"): i for i in (llm_verdict or {}).get("criteria", [])}
    results = []
    for crit in criteria["criteria"]:
        kind = crit["kind"]
        if kind == "llm":
            item = llm_items.get(crit["id"])
            result, detail = (validate_llm_item(inc, crit, item) if item
                              else (PENDING, "awaiting LLM evaluator"))
        else:
            result, detail = CHECKS[crit["check"]["type"]](inc, crit["check"], offline=offline)
        results.append({"id": crit["id"], "gate": crit["gate"], "kind": kind,
                        "result": result, "detail": detail})

    gates = [s["id"] for s in criteria["stages"] if any(c["gate"] == s["id"] for c in criteria["criteria"])]
    gate_status = {}
    for g in gates:
        rs = [r["result"] for r in results if r["gate"] == g]
        gate_status[g] = PASS if all(r == PASS for r in rs) else (FAIL if FAIL in rs else PENDING)

    current = next((g for g in gates if gate_status[g] != PASS), None)
    if current is None:
        decision = re.search(r"(?m)^Decision:\s*(\S+)", read(inc / "decision.md") or "")
        current = {"hold": "HOLD", "continue": "S40"}.get(decision.group(1) if decision else "", "S90")

    names = {s["id"]: s["name"] for s in criteria["stages"]}
    return {
        "incubation": inc.name,
        "criteria_version": criteria.get("version"),
        "evaluator": (llm_verdict or {}).get("evaluator"),
        "current_stage": current,
        "current_stage_name": names.get(current, current),
        "gates": gate_status,
        "results": results,
    }


def render(report: dict) -> str:
    mark = {PASS: "✅", FAIL: "❌", PENDING: "⏳"}
    out = [f"# {report['incubation']} — {report['current_stage_name']}", ""]
    for gate, status in report["gates"].items():
        out.append(f"## {gate} gate: {mark[status]} {status}")
        for r in report["results"]:
            if r["gate"] == gate:
                out.append(f"- {mark[r['result']]} {r['id']} [{r['kind']}] — {r['detail']}")
        out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("incubation", type=Path)
    ap.add_argument("--criteria", type=Path, default=DEFAULT_CRITERIA)
    ap.add_argument("--llm-verdict", type=Path)
    ap.add_argument("--offline", action="store_true", help="skip gh lookups for external criteria")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if not args.incubation.is_dir():
        print(f"not a directory: {args.incubation}", file=sys.stderr)
        return 2
    criteria = json.loads(args.criteria.read_text(encoding="utf-8"))
    verdict = json.loads(args.llm_verdict.read_text(encoding="utf-8")) if args.llm_verdict else None
    report = verify(args.incubation, criteria, verdict, args.offline)
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
