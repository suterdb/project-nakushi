# MVP Scope — Shelfnote

## One-line MVP
ISBN 바코드를 찍어 장서를 등록하고, 서점에서 바코드를 다시 찍으면 보유 여부를 바로 알려주는 모바일 웹.

## In Scope (max 3 flows)
| Flow | User action | System behavior | Output |
|---|---|---|---|
| 1 | 집에서 책 바코드를 촬영 | ISBN으로 도서 정보를 조회해 내 장서에 저장 | 등록된 책 카드 |
| 2 | 서점에서 바코드를 촬영 | 내 장서에서 같은 ISBN이 있는지 조회 | "보유 중 / 미보유" 표시 |
| 3 | (시스템) 매일 09:00 스케줄 실행 | 도서관 신간 RSS를 수집해 내 장서와 같은 저자의 신간을 저장 | 다음 접속 시 홈 상단에 "관심 저자 신간" 카드 노출 |

## Out of Scope (not now)
- 친구 장서 보기 등 소셜 기능
- 전자책 플랫폼 연동
- 대출 관리

## Validation Criteria (measurable)
- [ ] 테스터 10명 중 8명 이상이 첫 주에 책 30권 이상을 등록한다.
- [ ] 4주 동안 "보유 여부 조회"가 테스터 1인당 평균 주 1회 이상 발생한다.

## Assumptions
- 대부분의 국내 종이책에는 ISBN 바코드가 인쇄되어 있다.
