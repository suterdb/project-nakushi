# ADR-002 — Architecture

- Date: 2026-12-30
- Status: Accepted
- Scope: Incubation: Shelfnote

## Context
화면 3개, API 3개 규모.

## Decision
Next.js 단일 앱. 바코드 인식은 브라우저에서 처리하고 서버는 ISBN 조회와 저장만 담당한다.

## Alternatives Considered
- Option A: 네이티브 앱 — 배포 비용이 큼

## Consequences
- Pros: 단순함
