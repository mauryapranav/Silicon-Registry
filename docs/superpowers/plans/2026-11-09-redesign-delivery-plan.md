# Redesign delivery plan

Date: 2026-11-09. Approved to begin 2026-11-10; first containment batch in progress. Full stages are not yet complete. See [implementation ledger](../../operations/rebuild-progress.md).
Authoritative requirements: [ground-up design](../specs/2026-11-09-ground-up-redesign.md).

Build in reviewable batches. One architectural concern per batch; no simultaneous framework upgrade, folder move and schema rewrite. Each stage has an observable exit condition. Durations depend on measured baseline and available study time; no invented completion dates.

## Stage 0 — Reproduce and protect

- Record Python/Node/database versions, deployment entrypoints and configuration requirements without printing secrets.
- Inventory migrations, models, URLs, generic relation content types, media paths and approved/private record counts on a safe copy.
- Establish an isolated PostgreSQL test database and non-sensitive fixtures for each existing report type, deleted author and missing relation.
- Run Django checks, baseline test discovery and public route smoke checks; record current failures honestly.
- Backup and restore database plus media to a disposable destination. Guard or replace the password-resetting demo seed command.
- Output `docs/operations/baseline.md` and a reproducible local run guide.

Exit: application can be exercised on isolated data; restore integrity confirmed; no tests touch configured live data.

## Stage 1 — Close existing security and integrity defects

- In `registry/api.py` and serializers, temporarily deny unsafe generic report/comment writes; remove public emails and privileged writable fields.
- Add object ownership, private queryset filtering and admin-only role assignment where writes remain.
- Replace raw spec field mutation with typed allowlists; protect evidence access and rendered text.
- Correct conflicting approval paths and duplicate trust handling, with transactional regression tests.
- Route admin/moderator decisions through one operation; remove model-save publication resets and signal accounting only once their replacement is tested.
- Require deployment secrets, disable DEBUG by default in production, reduce OAuth scopes, validate storage and limits.

Exit: cross-user update/delete, privilege changes, public private-data leakage, repeat approvals and double penalties have failing-before/passing-after tests. Repeated approval and concurrent decisions are tested on PostgreSQL.
Rollback: revert individual compatible patches; do not reopen known unsafe API writes to restore convenience.

## Stage 2 — Establish separate applications and contract

- Move existing Python project to `backend/` without changing Django app labels or migration history. Update start commands, static/media paths and deployment config in the same move batch.
- Add `frontend/` with pinned Next/React/TypeScript and compiled styling; choose exact supported versions from official docs/advisories.
- Introduce generated OpenAPI, frontend types and contract-drift checks; implement one read-only hardware detail vertical slice using actual API data.
- Configure a local same-origin gateway with explicit page/API/auth/admin routes.
- Implement and verify allauth session login/callback/logout, CSRF, private fetch behavior and session expiry before building all private screens.
- Add CI checks for backend, frontend and contract; document one-command-equivalent startup without paid accounts.

Exit: real hardware detail renders in Next, auth works through the gateway, private responses cannot enter shared caches, Django migrations/content types still match baseline. Existing public site remains available until parity.
Rollback: route public pages to legacy templates; keep security patches and contract intact.

## Stage 3 — Implement the evidence core

- Add draft/revision/environment/observation/decision records and publication pointers alongside existing tables.
- Implement named workflow operations with actor checks, version conflicts, locking, idempotency and unique trust causes.
- Add OEM/custom/standalone subject documents; configuration instances and snapshot provenance.
- Add limited evidence storage and authorized downloads; validate size/content, metadata removal and orphan cleanup.
- Add catalog proposal resolution and duplicate/alias matching; prevent publication of unresolved ambiguous identities.
- Implement backfill dry-run and idempotent import; record rejected/ambiguous mappings and legacy unknown context.
- Implement the public evidence selector once; use it for every summary/detail API.

Exit: save → preview → submit → approve/reject → revise → retract works through the API; private/legacy/standalone fixtures behave correctly; retries/concurrent saves/reviews do not corrupt history; backfill count/hash reconciliation passes.
Rollback: additive tables remain; legacy reads continue; no destructive migration.

## Stage 4 — Build complete user journeys

- Implement search and detail pages with URL filters, variant distinctions and genuine empty/error states.
- Build the five-section contribution flow with partial saves, preview, missing-catalog proposals and session recovery.
- Build account contribution status/history and correction flow.
- Build reviewer queue, full evidence/diff view, reasoned decisions and role-safe operations.
- Add comments/flags through authorized APIs; bind workaround evidence to revisions.
- Add comparison for up to three subjects after single-subject summaries are correct.
- Implement tokens and shared primitives from the design; apply keyboard, focus, responsive and long-content checks as each journey lands.

Exit: Playwright core journeys pass against the real backend; no fixtures masquerade as production evidence; accessible keyboard journey passes; unsupported actions are absent or honestly disabled.
Rollback: route incomplete journeys to legacy equivalents only where they use the safe workflow; never bypass new authorization.

## Stage 5 — Search, performance and operational proof

- Replace whole-table fuzzy scans with normalized/alias indexes and PostgreSQL full-text/trigram matching as measured useful.
- Add bounded filters/pagination, query-count checks and representative query-plan inspection.
- Measure the design's 10,000-report/10-client workload; record machine, query plans, p95 and frontend lab results.
- Check WCAG target manually and automatically at 360px, desktop and 200% zoom.
- Add sanitized request logging, readiness/liveness, disk/backup failure reporting and a timed restore rehearsal.
- Confirm actual free/Student Pack capacity, persistent media, backup destination, limits and credit-expiry/export plan. Remain local/read-only if this fails.

Exit: documented quality budgets pass or explicit scoped exceptions are approved; no unknown critical permission/privacy issues; deployment can restore within its tested target.

## Stage 6 — Cut over and pilot

- Announce a write-maintenance window; backup, final idempotent backfill and reconcile counts/IDs/generic relations/media checksums.
- Route all writers to the new workflow and all public pages to Next; preserve legacy URL redirects.
- Verify production auth/CSRF, one actual contribution/review, evidence authorization, error logs and summary visibility.
- Keep old tables; retire public HTMX routes/assets only after parity verification.
- Run a small contributor pilot; measure failed searches, draft completion, unresolved proposals, review backlog and reported mistakes without collecting unnecessary personal data.
- Publish known limitations and clarify that reviewed evidence is not hardware certification.

Exit: real contributors can complete the intended journeys; backups/restore and rollback procedure are documented; unresolved issues have owners.
Rollback after new writes: compatible release or read-only maintenance, not restoration of unsafe old writers. Never overwrite new submissions with an old backup silently.

## Stage 7 — Expand only from demonstrated needs

Candidate work: reproducible probe import, richer hardware identity, notifications, background jobs, search service or assisted report extraction. Each needs evidence of demand and free-cost feasibility. No AI-generated compatibility verdicts, automatic trust-based publication, microservices or broad chat subsystem by default.

## Minimum release test matrix

| Axis | Cases |
|---|---|
| Actor | anonymous, owner, other member, moderator, admin, deleted author |
| Subject | OEM variant, custom desktop, standalone component, legacy ambiguous |
| State | incomplete draft, pending, rejected, published, pending correction, retracted |
| Concurrency | stale save, repeated submit, same-key changed payload, competing approval/rejection |
| Privacy | direct ID guessing, list counts, nested identities, media URL, server cache, logs |
| Environment | complete new test, optional unknown, legacy missing kernel, conflicting evidence |
| Migration | repeat import, ID/URL preservation, generic relations, no invented reviewer/context, post-cutover rollback |

Tests target externally meaningful behavior. Do not add tests that only assert implementation structure. Use disposable PostgreSQL for transaction semantics and a local test evidence directory.
