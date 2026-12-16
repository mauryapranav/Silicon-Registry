# Layered rebuild ledger

Plan: `docs/superpowers/plans/2026-11-09-redesign-delivery-plan.md`
Design approved for implementation by user on 2026-11-10.

## Baseline

- Existing Git history retained; `git init` reinitialized repository; branch `codex/layered-rebuild` from `3cf4b43`.
- Installed Django 6.0.3 and DRF 3.17.0. No dependency upgrade in the first batch.
- Docker CLI exists, but Linux engine is not running; no PostgreSQL CLI discovered on PATH.
- Ruling: use the existing working directory on a dedicated branch rather than a new worktree, preserving the user-visible workspace and untracked design documents. No merge/push/commit requested.
- Ruling: first batch is isolated regression infrastructure and API/demo-data containment. SQLite tests prove request behavior only; PostgreSQL concurrency, live data inventory, backup/restore and later layers remain open gates.
- Ruling: no live database, existing media or database dumps are modified. Cleanup is restricted to inspected unused scripts with unsafe demo/test writes and the replaced empty test module.

## Layer 1: API and demo-data containment

Implemented: generic legacy report/comment writes are disabled until purpose-built authorized contribution endpoints replace them (405 for authenticated callers; anonymous unsafe requests are rejected by authentication first with 403). Public reads and authenticated voting remain available. Public and nested identity responses omit email. Private comments are excluded from both list and detail queries. Legacy response serializers are read-only. Maintainers cannot assign roles or promote themselves via the moderator user view.

Demo seeding now requires explicit development opt-in and DEBUG; existing account credentials, roles and scores are preserved; new demo users have unusable passwords. Removed unused ignored `backend_test.py` (writes a +10 trust event into configured data) and `seed_data_d.py` (alternate known-password seeder). Replaced empty `registry/tests.py` with a real test package. Retained `check_db.py`, existing dumps, media and generated assets pending later cleanup gates.

Verification on 2026-11-10:

- Initial 15 tests: 18 failing assertions/subtests reproduced unsafe writes, email/private-comment leaks and seed behavior; fixes passed all 15.
- Added role tests: two failed before fix; all three passed after restricting the view.
- Complete isolated suite: 18 tests passed; Django checks: no issues.
- `makemigrations --check --dry-run --settings=silicon_registry.test_settings`: no changes detected.
- Fresh independent review found no material introduced defect. Reviewer reran the 18 tests and passed three additional ephemeral checks: full seed rerun/count preservation, existing account preservation, and expanded actor/method coverage. Those three exploratory checks are not committed regression tests.
- Documentation local links and tracked diff whitespace checks passed. No production database migrations, backups, deployments, commits or pushes performed.
- Review ruling: pre-existing demo-account passwords are not rotated automatically; changing real account credentials without identifying the accounts would be unsafe. Deployments that previously ran the demo seed need a separate account audit.
- Minor deferred: promote the reviewer's expanded actor/method matrix and full seed rerun checks into permanent tests as those surfaces evolve. The present 18 regression tests remain the repeatable baseline.

## Layer 2: legacy moderation and accounting — 2026-11-11

Implemented and independently reviewed. Nine new tests reproduced double rewards, duplicate penalties, low-trust status resets, missing reasons and self-review. Added a shared transactional module, a one-to-one legacy report decision audit, unique reward causes and explicit accounted markers. Views and admin actions use the same operations. Admin status, ledger and score fields are no longer directly editable. Removed the trust signal and automatic moderation save hook; reports still default to pending.

Ruling: this is a bridge for existing reports, not the later immutable revision workflow. One final decision per legacy report; a same-verdict retry is a no-op, a conflicting verdict returns 409. Existing final reports are not rewarded again or assigned invented reviewers. New approval awards +1 once, as specified in the approved design. Admin bulk approval records an explicit admin-action reason.

Ruling: migration 0004 preserves all existing score totals. Previously positive or already-approved events are marked accounted solely to prevent replay, not to claim historical accuracy. Pending negative events remain eligible. Historical double charges cannot be safely reconstructed from available fields and are not silently recalculated. Migration rollback to old signal-based code is unsafe after new writes; prefer a compatible release or read-only maintenance.

Migration applies only to disposable test databases so far. No configured application database has been migrated. PostgreSQL locking and concurrency remain unverified.

Verification: all 38 isolated regression tests pass, including a real migration from schema 0003 to 0004 preserving legacy balances; an injected accounting failure rolls back both audit and report status. Django system checks and tracked whitespace checks pass; migration drift check reports no changes.

Independent review found two important stale-save gaps: read-only admin fields were still included in full model saves, allowing old Report/User forms to erase workflow changes and old TrustEvent forms to reopen penalties. Four regression tests reproduced these effects before the fix and passed afterward. Ledger detail forms now forbid changes. A shared save-column guard preserves workflow-owned fields on ordinary existing-instance saves, including profile edits outside admin; explicit `update_fields` attempts to edit protected fields are rejected. Actual moderation/accounting writes remain explicit transactional QuerySet updates. This guard neither calculates scores nor decides publication.

Review ruling: existing admin-managed report content is still mutable in this legacy bridge; full submitted snapshots and revision-bound review are the later evidence-core stage. Historical accounting reconciliation and real PostgreSQL concurrent execution remain open gates. No new deployment-readiness claim is made.

## Layers 3–5 in progress: 2026-11-11

User explicitly requested continuous completion of all layers. Switched independent frontend/evidence/operations tasks to the installed Superpowers subagent workflow; root owns integration and final verification. No commits or deployment requested.

- Typed spec proposals now use an explicit field allowlist, model type/choice validation, positive finite numeric checks and reviewer permissions. Both admin and moderator routes invoke one transactional operation. Self-review and conflicting final decisions are rejected.
- Component summaries now exclude unpublished observations and include standalone direct reports.
- Legacy attachments now use permission-checked downloads with attachment disposition and no-store; raw report media is no longer mounted by Django. Avatars remain public. The deployment gateway must preserve this restriction.
- Backend sources moved to `backend/` with app labels and migration history unchanged. Existing root media path retained. Deployment entrypoints updated; automatic migration on server startup removed.
- DEBUG defaults false, missing production secret fails configuration, storage uses Django 6 STORAGES, GitHub scopes no longer include repository access.
- Added allauth headless browser integration and CSRF/session endpoint. An actual CSRF-enforced test verifies anonymous login rejection without token, successful login with token, token refresh and logout. Last full suite before auth: 46 passing tests; auth test independently passed.
- Docker Desktop launch attempted hidden; Docker Linux engine still unavailable. No live database connected or migrated. PostgreSQL concurrency, backup restore and public deployment remain unverified gates.

The next entry records the resulting integration and verification.

## Local integration and verification — 2026-11-23

- Built the separate Next.js frontend and Django backend. PostgreSQL 17.11 and Caddy run in the local Compose stack. The public catalog, exact tested variants, filtered hardware evidence, comparison, account, drafts and reviewer queue are React routes. Important old machine/component URLs resolve to new pages.
- Introduced immutable submitted revisions, versioned drafts, a review audit and final publication pointer. Pending updates do not enter summaries. Retractions remove the current evidence and its files. One reward is recorded per first publication.
- Evidence uploads accept bounded UTF-8 text or re-encoded PNG/JPEG/WebP images. Files are bound to their draft or immutable revision. The maximum is five 5 MiB files per draft. Bytes are in PostgreSQL so submission and rollback can be transactional. Keep an eye on database/storage growth during the pilot.
- Added catalog proposal review, exact variant identifiers, revision-specific comments, report flags, and public feature counts grouped by test environment. Catalog proposals match canonical hardware before contribution. If an item is absent, a staff member can add it in Django admin before a reviewer accepts the match.
- Added an OpenAPI source contract and generated TypeScript types. CI checks generated-type drift, builds the frontend and runs isolated SQLite and PostgreSQL suites.
- Independently reviewed and fixed four issues: stale editor notes during save, inflated joined vote counts, disclosure of previously private legacy evidence after a new approval, and distinguishable errors for inaccessible contributions. Added regression coverage for the legacy privacy case.
- Reinitialized the existing Git repository and worked on `codex/layered-rebuild`. Removed tracked virtual environment and generated static output from the Git index, preserving working local installations. Removed unused unsafe scripts and the obsolete accounting signal. No production database or media was modified.

### Measurements

- PostgreSQL 17.11 passed all 59 backend tests, including a real two-reviewer race and the final environment-filter and draft-discard changes.
- Chrome on a 360px viewport passed through the Compose gateway and PostgreSQL with two login sessions, draft save, upload, preview, submission, review, public read, discussion and retraction. The smoke test checks keyboard entry, viewport overflow and serious/critical axe findings on catalog/report screens.
- Warm server-side request timings on Ryzen 7 250 with 10,000 synthetic reports, ten concurrent clients and 100 requests per endpoint. Search p95 306.4 ms, hardware reports p95 420.9 ms, feature summary p95 119.6 ms. These use Django's test client and actual PostgreSQL, so they measure application/database latency without network or browser overhead.
- PostgreSQL dump and restore rehearsal completed in 2.25 seconds on disposable synthetic data. Restored 10,000 reports, 10,000 revisions, 10,000 observations and 10,000 publication records. Both backup guard/checksum unit tests passed. The three frontend unit tests, OpenAPI type drift check, Compose configuration and repository documentation link checks also passed. Restore of existing production data and linked media has not been rehearsed.

### Release gates still open

- Public cutover and real contributor pilot require an authorized host, verified production backups, an actual legacy-data inventory, and an agreed maintenance window. Run the idempotent legacy publication backfill on a disposable copy first.
- Test GitHub callbacks and email workflows on the selected public origin. Local browser verification covers password-based sessions. Production mail delivery needs configuration.
- Verify production storage/backup capacity and measure public web vitals after launch. Automated axe coverage spans the checked pages only. Complete manual screen-reader and zoom checks before public release.
- Keep legacy templates and schema available until migration parity is verified against real records. Feature evidence, catalog proposals, and operation ledgers currently have bounded lists and simple text matching. PostgreSQL search extensions and a dedicated alias directory can be reconsidered if actual search accuracy or latency falls short.

## Community features

- Published report and hardware feature scores derive from outcome weights and expose tested, untested and absent counts. Old medal labels remain separate. Different tested host configurations are not blended for the same component.
- Contributor profiles and rankings show audited reputation and public reports. A first report approval rewards one point. Retractions remove compatibility evidence and retain prior accounting.
- Support groups support private requests, decision reasons, public threads, join/leave, member posting, resolve/reopen and proposer-only decline reasons. Admin cannot overwrite the review fields, and moderation checks the expected prior state under the database row lock.
- Added the [GLM research prompt](../data-seeding-prompt.md). It requests source-backed catalog records and separately attributable test observations. It makes no writes and cannot create scores or fictional contributor identities.

Verification: 65 PostgreSQL tests passed. The Chrome smoke test exercised report scores, contributor reputation, private group proposal, moderator approval, membership and discussion. Automated accessibility checks passed on the covered screens.

## Reviewed catalog and discovery — 2026-11-29

The local PostgreSQL catalog now contains the reviewed shortlist of three HP laptop variants, ten components and four Debian/Ubuntu releases. The [research review](../../data/research/review.md) records which identities and observations were held. Import preserves catalog provenance separately from Linux observations. Exact SKU matches rank above partial matches and link directly to the relevant hardware variant.

## HTTPS deployment rehearsal

The separate public Compose profile built and booted with a fresh PostgreSQL database. A client using the rehearsal's local CA verified the homepage, readiness endpoint, Secure CSRF and session cookies, blocked public signup and successful sign-in with a provisioned account. This rehearsal validates the configuration and leaves public DNS, certificates, restoration of existing data and pilot operation to the selected host.
