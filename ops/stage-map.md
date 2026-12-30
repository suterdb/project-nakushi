# 🧭 Nakushi Stage Map (Global)

This document defines the universal stages for any incubation under `/incubations/*`.

Exit criteria live in one place: `/ops/verification/criteria.json` (ADR-006).
This map names each stage's objective, artifacts, and gate; it does not restate criteria.

## How stage is determined
1. Run the verifier — it is the only judge of stage:
   ```
   python3 scripts/verify/run_evaluator.py incubations/<name> --verify   # LLM evaluator + verifier
   python3 scripts/verify/nakushi_verify.py incubations/<name>           # script layer only (no LLM cost)
   ```
2. Each stage has a **gate**: every criterion in `criteria.json` with that `gate` must pass.
   CURRENT_STAGE is the first stage whose gate has not passed.
3. Criterion kinds:
   - `auto` / `record` — checked by script
   - `external` — checked by script via `gh` (`--offline` leaves them pending)
   - `llm` — judged by a separate, tool-less evaluator (`prompts/nakushi-evaluator.md`) that sees only
     the criterion's evidence files; a `pass` is accepted only if its quotes exist verbatim in those
     files. Without an evaluator run these stay `pending`.
   - Changing `criteria.json`, the evaluator prompt, or the model requires
     `python3 scripts/verify/eval_evaluator.py --repeat 2` with zero false passes; commit its run record
     from `ops/verification/eval-runs/`.
4. Do not hand-edit CURRENT_STAGE in `stage.md`; it follows the verifier output.

---

## Stage 00 — Problem Defined
**Objective:** crystalize the problem and target user.
**Artifacts:** `problem.md`
**Gate:** `S00.*`
**Next artifacts:** `mvp-scope.md`, `experiment-notes.md`

---

## Stage 10 — MVP Defined
**Objective:** define the smallest product that can validate the key hypothesis.
**Artifacts:** `mvp-scope.md`, `experiment-notes.md`
**Gate:** `S10.*`
**Next artifacts:** baseline ADRs in `incubations/<name>/decisions/` — `ADR-001-tech-stack.md`, `ADR-002-architecture.md`, `ADR-003-data-model.md` (deployment may be its own ADR or part of these)

---

## Stage 20 — Technical Baseline Fixed
**Objective:** remove technical ambiguity before coding.
**Artifacts:** `decisions/ADR-*.md` (incubation-scoped; `/ops/decisions/` holds Nakushi-wide decisions only)
**Gate:** `S20.*`
**Next artifacts (in order):**
1. `spec.md` — synthesizes problem + mvp-scope + ADRs into one reference (screens, APIs, data model, out-of-scope). Written before the plan; the plan derives from it.
2. `implementation-plan.md`
3. `vertical-slice-01.md`
4. `github-issues.md` — issue URLs grouped by slice

---

## Stage 30 — Execution Ready
**Objective:** translate plans into executable tasks.
**Artifacts:** `spec.md`, `implementation-plan.md`, `vertical-slice-01.md`, `github-issues.md`
**Gate:** `S30.*`
**Next artifacts:** first vertical slice merged, weekly reports

---

## Stage 40 — Active Build
**Objective:** build slices, then validate with real users or proxy tests.
**Artifacts:** `validation.md` (merged slice PRs, method, measured results), `decision.md` (owner only)
**Gate:** `S40.*`
**Next:** follows the owner's `decision.md` — `continue` stays in Stage 40, `hold` → Hold, `spin-off` / `archive` → Stage 90

---

## Hold
**Objective:** an intentional pause, distinct from drifting.
**Entered by:** `decision.md` with `Decision: hold` and a resume condition.

---

## Stage 90 — Archived / Spun-off
**Objective:** the incubation is concluded.
**Artifacts:** `decision.md` (`spin-off` with the new repo link, or `archive` with what is kept)
