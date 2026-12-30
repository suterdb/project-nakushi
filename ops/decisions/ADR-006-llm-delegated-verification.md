# ADR-006 — LLM-Delegated Stage Verification

- Date: 2026-12-30
- Status: Accepted
- Scope: Nakushi

## Context

인큐베이션의 스테이지 판정을 사람 대신 LLM에게 맡기려 한다. 현재 구조로는 위임이 성립하지 않는다.

- **기준이 산문으로 4곳에 흩어져 있다**: `ops/stage-map.md`, `ops/playbook.md` §3, `ops/checklists/service-sequence-v1.md`(다른 번호 체계), `EXECUTION_PROTOCOL.md` §4. 평가자가 어느 버전을 따를지부터 불확정이다.
- **작성자가 자기 문서를 채점한다**: `prompts/nakushi-next-step.md`가 평가와 생성을 한 번에 한다. Linet Stage 30의 근거 "CRUD 수준이라 1~3일 내 가능하다고 판단"은 근거가 아니라 의견인데 통과했다. Linet `mvp-scope.md`는 스스로 "측정 대신 정성 확인"이라 적었는데도 Stage 10 기준 "validation criteria is measurable"을 통과했다.
- **상태가 판정 결과가 아니라 손으로 쓴 주장이다**: `stage.md`의 `CURRENT_STAGE`는 수동 편집값이라, Linet은 실제 진행과 4개월간 어긋났는데 아무것도 경고하지 않았다.
- **검증을 실행하는 주체가 없다**: daily report, snapshot, 주간 리포트 모두 사람이 기억해야 돌아가고, 실제로 돌지 않았다.

## Decision

**스테이지 검증을 "LLM 판정을 포함한 파이프라인"으로 만들고, 상태는 그 판정 결과에서만 파생한다.**

1. **기준 단일 출처** — `ops/verification/criteria.json`. 기준마다 `id`, `gate`(어느 스테이지의 종료 조건인지), `kind`, 검사 내용, 근거 파일을 가진다. 다른 문서는 기준을 재기술하지 않고 ID로 가리킨다.
2. **`kind` 4종, LLM에게는 판단만 맡긴다**
   - `auto`: 스크립트가 판정 (파일/섹션 존재, 줄 수, 항목 수, API 경로 대조)
   - `external`: 스크립트가 `gh`로 외부 상태 확인 (이슈 존재, PR 머지)
   - `llm`: 판단이 필요한 것만. 루브릭(`question`/`pass_if`/`fail_if`)으로 판정
   - `record`: 사람의 결정이 기록됐는지만 스크립트가 확인 (아래 6번)
3. **작성자/평가자 분리** — 평가 LLM은 새 컨텍스트에서 읽기 전용 도구로만 실행하고 문서를 쓰지 않는다. 문서를 생성한 세션은 그 문서를 평가하지 않는다.
4. **인용 대조로 환각 차단** — `llm` 기준의 `pass`는 해당 기준의 `evidence` 파일에서 그대로 옮긴 인용이 1개 이상 있어야 한다. 스크립트가 인용 문장이 파일에 실제로 있는지 대조하고, 없으면 `fail`로 강등한다.
5. **상태는 verdict에서 파생** — 현재 스테이지 = 모든 기준을 통과하지 못한 첫 번째 gate. `stage.md`의 `CURRENT_STAGE`는 손으로 고치지 않고 verifier 출력으로 갱신한다.
6. **사람의 몫은 결정과 머지** — Stage 40의 spin-off / continue / archive / hold는 owner가 결정해 `decision.md`에 기록한다. 평가자는 기록이 있고 형식이 맞는지만 확인한다(`record`). 스테이지가 올라가는 변경은 PR로 자동 생성되고, 머지는 owner가 한다.
7. **자동 실행** — GitHub Actions에서 `incubations/**`를 바꾸는 PR과 주간 cron으로 실행한다. 로컬 실행(`claude -p`)은 수동 경로로 남긴다.
8. **평가자 회귀 테스트** — `ops/verification/fixtures/`에 통과/실패가 정해진 예제 인큐베이션을 둔다. 기준·프롬프트·모델을 바꿀 때 fixture 기대값을 만족해야 한다.
9. **평가 범위를 인큐베이션 단위로 고정**
   - 인큐베이션 전용 ADR은 `incubations/<name>/decisions/`에 둔다. `ops/decisions/`에는 이 ADR처럼 Nakushi 전체 결정만 남긴다.
   - 모호한 기준은 측정 가능하게 고친다. 예: "vertical slice can be built in 1–3 days" → "slice는 API 4개 이하(`auto`) + mvp-scope의 플로우 1개만 구현(`llm`)".

### Phases
- **P1 (이 ADR과 함께)**: `criteria.json`, 결정적 verifier + 인용 대조(`scripts/verify/`), fixture, `validation.md`/`decision.md` 템플릿, `stage-map.md`를 기준 ID 참조로 전환
- **P2**: 평가자 프롬프트 + headless 실행 + fixture로 평가자 정확도 측정. `nakushi-next-step.md`에서 평가 기능 제거(생성 전용)
- **P3**: GitHub Actions(PR + 주간 cron), 스테이지 갱신 PR 자동 생성, `stage.md` 자동 갱신
- **P4**: Hold/방치 감지, 입구 재작성(`/nakushi-new-idea` 커밋, 고장 난 init 스크립트 정리), 중복 문서 정리(playbook §3, `service-sequence-v1.md`, OVERLAY 프롬프트), Linet ADR 이동(Linet 보류 해제 시)

## Alternatives Considered
- Option A: 현행 유지 + 프롬프트 강화 — 자기 채점과 상태 드리프트를 해결하지 못함. 기각
- Option B: 모든 기준을 LLM이 판정 — 셀 수 있는 것까지 LLM에 맡기면 재현성이 떨어지고 비용만 늘어남. 기각
- Option C: 사람 검토 유지 — 실행 주체가 없다는 것이 Linet에서 이미 드러남. 기각
- Option D: 기준을 YAML로 작성 — 가독성은 좋지만 로컬/CI에 PyYAML 의존성이 생김. 표준 라이브러리로 읽히는 JSON 채택
- Option E: 로컬 `claude -p`만 사용 — 자동 실행이 안 되어 C와 같은 문제가 남음. Actions를 기본으로 하고 로컬은 보조

## Consequences
- Pros: 기준이 한 곳에 있어 문서 간 불일치가 사라짐. 셀 수 있는 기준은 결정적으로 재현됨. 상태 드리프트가 자동으로 드러남. 평가자 품질을 fixture로 측정할 수 있음
- Cons: Actions에 API 키 secret과 호출 비용이 필요함. 템플릿 헤딩을 기준에 맞춰 써야 함(별칭은 허용). 기존 Linet 문서는 새 기준으로 재평가하면 Stage 10부터 떨어질 수 있음(정성 검증, 공용 폴더의 ADR)
- Risks:
  - LLM 판정이 실행마다 흔들릴 수 있음 → verdict에 모델/프롬프트 버전 기록, fixture 회귀 테스트
  - 인용은 맞는데 판단이 틀릴 수 있음 → 인용 대조는 환각만 막을 뿐 판단 품질은 fixture로만 관리됨
  - 기준이 지나치게 형식적이면 "형식만 맞춘 문서"가 통과함 → `auto`와 `llm`을 같은 기준에 짝지어 운용

## Rollback Plan
P1 산출물(`ops/verification/`, `scripts/verify/`, 템플릿 2개)은 추가 파일이라 삭제만 하면 된다. `stage-map.md`의 산문 기준은 이 ADR 직전 커밋에 있으므로 해당 파일만 revert하면 수동 판정 방식으로 돌아간다. P3 이후에는 workflow를 비활성화하면 자동 실행이 멈추고, `stage.md`는 마지막 값 그대로 수동 관리로 돌아간다.
