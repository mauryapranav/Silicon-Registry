# ADR-001: Separate public UI and centralize evidence publication

> **Status**: Accepted
> **Created**: 2026-11-09

## Context

The user requires separate frontend/backend applications and free tools. Existing publication rules occur in API handlers, model saves, signals, moderator views and admin actions. Source tracing found ownership gaps, inconsistent approval, duplicate trust accounting and unpublished observations entering public summaries. Replacing the frontend alone would preserve those defects.

Hardware compatibility depends on configuration, Linux environment and individual features. Existing identifiers and unknown historical context must survive migration.

## Decision

We will use a Next.js/React/TypeScript public frontend and one modular Django/DRF backend in a monorepo, with same-origin routing and Django-owned sessions, authorization and PostgreSQL. Django admin remains internal. Public HTMX/templates retire after parity.

We will implement a guided workflow with one active draft or pending revision per report. Submission creates an immutable snapshot. Named operations centralize permissions, draft versions, idempotency and transactional review. Approval updates publication and its eligible trust cause atomically. Summaries use published feature evidence grouped by context.

We will migrate additively and preserve report IDs and legacy provenance. See the [full design](../../superpowers/specs/2026-11-09-ground-up-redesign.md).

## Status

Accepted on 2026-11-10 when the user authorized implementation. The split applications and revision workflow are implemented and validated locally. Production cutover remains a separate release step.

## Consequences

- UI and backend evolve through a checked contract; policy has one owner.
- Immutable revisions preserve what was reviewed; atomic decisions prevent retry-driven trust inflation.
- Two runtimes increase deployment, session integration and contract-maintenance work.
- Whole-document draft saves produce coarse conflicts; collaborative branching is deferred.
- Persistent evidence and backups require verified hosting capacity; free software does not guarantee free hosting.
- Migration must preserve unknown legacy facts rather than manufacture missing information.

## Alternatives Considered

| Alternative | Why it lost |
|---|---|
| Modular Django with public HTMX | Simpler operations, but contrary to the user's explicit separation requirement |
| Static React SPA | Cheaper rendering infrastructure; server-rendered catalog/report pages preferred, subject to hosting gate |
| JavaScript backend rewrite | No evidenced benefit justifying replacement of useful Django auth/admin and migration history |
| Microservices | Distributed consistency and operating cost without demonstrated need |
| Minimal command dispatcher | Small surface but obscures named lifecycle operations |
| Branching revision workspace | Merge and separate-publication complexity without an initial caller |
| Guided immutable workflow | Selected; retains correctness and history with simpler contribution journeys |
