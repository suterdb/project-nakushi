# MVP Scope — Shelfnote

## One-line MVP
ISBN 바코드를 찍어 장서를 등록하고, 서점에서 바코드를 다시 찍으면 보유 여부를 바로 알려주는 모바일 웹.

## In Scope (max 3 flows)
| Flow | User action | System behavior | Output |
|---|---|---|---|
| 1 | 장서 관리 | 장서 관리 기능 제공 | 편리한 관리 |
| 2 | 중복 구매 방지 | 중복 구매 방지 | - |
| 3 | (시스템) 매일 새벽 배치 실행 | 도서 메타데이터를 외부 API와 동기화해 저장 | - |

## Out of Scope (not now)
- 친구 장서 보기 등 소셜 기능
- 전자책 플랫폼 연동
- 대출 관리

## Validation Criteria (measurable)
- [ ] 테스터 10명 중 8명 이상이 첫 주에 책 30권 이상을 등록한다.
- [ ] 4주 동안 "보유 여부 조회"가 테스터 1인당 평균 주 1회 이상 발생한다.

## Assumptions
- 대부분의 국내 종이책에는 ISBN 바코드가 인쇄되어 있다.
