# ADR-003 — Data Model

- Date: 2026-12-30
- Status: Accepted
- Scope: Incubation: Shelfnote

## Context
장서와 사용자만 저장하면 된다.

## Decision
- User(id, email), Book(isbn, title, author), Shelf(user_id, isbn, created_at)

## Alternatives Considered
- Option A: Book 정보를 저장하지 않고 매번 외부 API 조회 — 응답 지연

## Consequences
- Pros: 테이블 3개

## Rollback Plan
(How to revert or mitigate if wrong?)
