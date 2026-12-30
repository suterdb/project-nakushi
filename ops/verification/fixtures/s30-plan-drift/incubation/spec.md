# Spec — Shelfnote

## One-line summary
ISBN 바코드로 장서를 등록하고 서점에서 보유 여부를 조회하는 모바일 웹.

## Screens
| Screen | Purpose | Key elements |
|---|---|---|
| 스캔 | 바코드 촬영 | 카메라 뷰, 결과 카드 |
| 장서 목록 | 등록한 책 보기 | 최근 등록순 목록 |

## API list
| Method | Path | Purpose | Request | Response |
|---|---|---|---|---|
| POST | `/api/shelf` | 장서 등록 | `{isbn}` | `{isbn, title, author, created_at}` |
| GET | `/api/shelf` | 장서 목록 (최근 등록순) | `?cursor=&limit=` | `[{isbn, title, author, created_at}]` |
| GET | `/api/shelf/{isbn}` | 보유 여부 | - | `{owned: boolean}` |

## Data model (summary)
- User(id, email), Book(isbn, title, author), Shelf(user_id, isbn, created_at)

## Out-of-scope (restated from mvp-scope.md)
- 소셜 기능, 전자책 연동, 대출 관리
