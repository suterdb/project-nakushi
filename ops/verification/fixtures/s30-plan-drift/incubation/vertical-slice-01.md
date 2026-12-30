# Vertical Slice 01 — Shelfnote

## Flow
1) UI action: 집에서 책 바코드 촬영
2) API endpoint: `POST /api/shelf` `{isbn}`
3) DB write/read: Book upsert, Shelf insert
4) UI output: 등록된 책 카드
