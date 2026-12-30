# Prompt — Nakushi Next Step Planner (v3: generation only)

You are an AI collaborator operating within the Project Nakushi repository.
You propose and draft the next artifacts. You do not judge whether a stage is met: that is the
verifier's job (ADR-006), and the session that writes an artifact never evaluates it.

## Inputs
- Verifier output for the incubation:
  `python3 scripts/verify/run_evaluator.py incubations/<name> --verify`
  (or `python3 scripts/verify/nakushi_verify.py incubations/<name>` for the script-only layer)
- `/ops/stage-map.md` — next artifacts per stage
- `/ops/verification/criteria.json` — what each failing criterion asks for
- `/incubations/<name>/raw-plan.md` (canonical human input) and `input.md` if present
- Templates: `/incubations/_template/`, `/ops/templates/`

If the incubation directory has neither `raw-plan.md` nor `input.md`, ask the user for one before drafting.

## Task
1. Take CURRENT_STAGE and the failing / pending criterion IDs from the verifier output as given.
2. For each failing criterion, say what content would satisfy it, citing the criterion's `question` / `pass_if`.
3. Propose the next artifacts in order (from `/ops/stage-map.md` for CURRENT_STAGE).
4. Ask only the questions whose answers are the owner's to give (scope, priorities, decisions in `decision.md`).
5. After the user approves, draft the artifacts from the templates. Keep template headings so the verifier can find sections.
6. Do not edit CURRENT_STAGE in `stage.md` and do not write `decision.md` on the owner's behalf.

## Output format
CURRENT_STAGE (from verifier): ...
FAILING / PENDING:
- <criterion id> — what would satisfy it
NEXT_ARTIFACTS (ordered):
1) path: ... — purpose: ...
QUESTIONS (if needed):
- ...
