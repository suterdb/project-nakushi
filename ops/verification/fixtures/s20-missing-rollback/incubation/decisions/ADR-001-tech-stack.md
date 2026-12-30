# ADR-001 — Tech Stack

- Date: 2026-12-30
- Status: Accepted
- Scope: Incubation: Shelfnote

## Context
바코드 촬영과 ISBN 조회만 하는 모바일 웹이라 서버 로직이 얇다.

## Decision
- Language: TypeScript 5
- Framework: Next.js 15 (App Router)
- Datastore: PostgreSQL 16 (Supabase 호스팅)
- Deploy: Vercel에 main 브랜치 push 시 자동 배포, DB는 Supabase 무료 플랜

## Alternatives Considered
- Option A: Spring Boot — 서버 로직 대비 보일러플레이트가 과함

## Consequences
- Pros: 프론트와 API를 한 리포에서 배포
- Cons: Vercel 무료 플랜의 함수 실행 시간 제한

## Rollback Plan
Supabase에서 pg_dump로 데이터를 내보낸 뒤 다른 PostgreSQL로 옮기고, Next.js API 라우트를 Express 서버로 이식한다.
