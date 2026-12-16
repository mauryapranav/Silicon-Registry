# Silicon Registry Stagewise Implementation Plan

> Updated synthesis: use the [2026-11-09 design](../specs/2026-11-09-ground-up-redesign.md) and [delivery plan](2026-11-09-redesign-delivery-plan.md) where they refine this earlier proposal.

> **For agentic workers:** Implement one stage at a time, with review at each exit gate. The writing-plans workflow recommends superpowers:subagent-driven-development or superpowers:executing-plans for execution; check skill availability before invoking either. This document is a product and delivery roadmap, not authorization to deploy or a complete code patch specification.

**Goal:** Build a trustworthy, free-to-operate community registry answering whether an exact laptop, PC configuration, or component works with a specified Linux environment, and what fixes are supported by evidence.

**Architecture:** Migrate the public product to a separate Next.js/React/TypeScript frontend and Django REST backend, with PostgreSQL owned by Django. Keep Report as the stable community-content record while introducing explicit hardware identity, test environment, and feature observations. Preserve standalone component reporting and migrate historical data without inventing missing facts.

**Architecture revision:** The user's frontend/backend separation decision supersedes the original HTMX recommendation. Read [the separated system design](2026-11-04-separated-system-design.md) for runtime boundaries, target folders, API contracts, session/CSRF handling, migration and deployment gates. File references below describe the current repository; after Stage 1B backend paths gain a `backend/` prefix. Public UI work from Stage 3 onward belongs in `frontend/src/app/` and `frontend/src/features/`, replacing the named legacy templates rather than expanding them.

**Tech Stack:** Repository declares Python 3.12 in deployment configuration, Django 6.0.3, DRF 3.17.0, allauth 65.15.0, PostgreSQL deployment with a MySQL fallback, Django templates, HTMX, and Tailwind CDN. These are recorded versions, not verified installed versions or recommendations to retain those exact patches indefinitely.

**Spec:** The product decisions, requirements, and acceptance gates in this document consolidate the user's ProtonDB-for-Linux-hardware brief and the preceding code review.

## Global constraints

- Free tools and technology; core features must not require a paid API or an expiring student credit balance.
- Linux compatibility for complete machines and standalone components remains in scope.
- Existing technology, UI, and schema may change when the change has a demonstrated benefit.
- Keep real community records, attribution, report URLs, and moderation history through migrations.
- Never represent example data, inferred compatibility, or an untested feature as a verified observation.
- Never run development seed scripts or destructive migration experiments against the configured production database.
- Completion requires evidence against each stage's exit gate, not merely implemented routes or database models.

## Review baseline and limitations

Reviewed against commit `3cf4b43`; working tree was clean before this document. Earlier exploration covered models, views, APIs, serializers, templates, migrations, admin, settings, seed scripts, deployment files, and README. This pass rechecked security and moderation paths, dependency declarations, seeds, and command-palette integration. No application or database tests were executed in this planning pass. Findings are source-traced; live deployment, actual data quality, installed versions, and hosting costs remain unverified.

Confirmed priorities:

| Finding | Evidence | Consequence |
|---|---|---|
| Report/comment API mutations check authentication but not ownership | `registry/api.py`, `registry/serializers.py` | Other contributors' content and attribution can be changed; comment verification is writable |
| User serializer includes email, including nested author data | `registry/serializers.py` | Public responses disclose private account information |
| Low-trust report save forces PENDING on every save | `registry/models.py`, moderator handlers in `registry/views.py` | Approval/rejection can be silently overridden |
| Penalty update occurs in both signal and view; repeated event saves apply again | `registry/signals.py`, `mod_trust` | Reputation totals are unreliable |
| Maintainers can assign any application role | `mod_required`, `mod_users` | No meaningful boundary around administrator appointment |
| Spec suggestion fields are accepted from POST and passed to setattr | `suggest_spec`, `mod_specs`, admin bulk action | Protected fields and invalid typed values can be applied |
| Public new-machine flow only points to existing-record report selectors | `machine_add.html`, `ReportForm` | Community cannot independently expand the catalog |
| Component page omits directly linked component reports and counts unapproved observations | `component_detail` | Evidence lists and compatibility numbers disagree |
| Detail template assumes machine and distro for every report | `report_detail.html` | Legitimate component-only and incomplete-context reports can fail to render |
| Seeds reset passwords to a fixed test password | `registry/management/commands/seed_data.py` | Running seed against real accounts is unsafe |
| Palette requests legacy API paths while expecting a paginated response | `base.html`, `api_machines`, `api_components` | Search integration is inconsistent; confirm through a browser regression test |
| Help-group UI and some partial endpoints are placeholders | `mod/groups.html`, `registry/views.py` | Database models overstate delivered features |
| No meaningful Django test suite | `registry/tests.py` | Changes lack regression protection |

## Decisions on the earlier ideas

**Separate frontend and backend.** Use Next.js with React and TypeScript for the product UI and Django/DRF for business logic and persistence. One repository contains two independently built applications. Route browser traffic through one public origin for session authentication. Retain one modular backend service and internal Django admin; remove public Django templates and HTMX after React feature parity. The tradeoff is a second runtime and explicit API/auth/cache integration work. Standardize PostgreSQL only after verifying where existing data lives.

**Refine the earlier Report replacement proposal.** Mandatory machine-plus-distro records would exclude standalone components and lose historical reports. Preserve Report IDs and interactions. Add structured tests to that record and require adequate environment context for new compatibility claims. Retain incomplete historical records with an explicit context-missing label and exclude them from context-specific summaries.

**Introduce identity progressively.** A manufacturer model, an OEM SKU, and a user's actual configuration are distinct. Custom desktops need a component configuration without a fictitious OEM model. Store PCI/USB vendor/device/subsystem IDs when known, allow aliases, and support unknown identity without false matching. Do not collect serial numbers or MAC addresses for identification.

**Change rating semantics.** Display feature outcomes, sample counts, dates, and disagreements first. A single successful report is one observation, not universal compatibility. Gold/Silver labels may remain as clearly labeled historical user ratings; introduce derived badges only after documented criteria exist. Moderation approval means reviewed content, not independent hardware testing.

**Simplify trust.** Repair the existing accounting first, then keep reputation informational. Do not use popularity votes as proof of compatibility or let a trust ratio override an explicit moderator decision. Defer complex automated moderation privileges.

**Defer help groups, chat, benchmark rankings, AI compatibility predictions, and a native app.** Require evidence of repeated user need before expanding into these areas. Battery/suspend observations can still belong to the core report without a competitive benchmark platform.

## Stage 0 — Establish a safe, reproducible baseline

**Depends on:** Nothing. **Deliverable:** A documented local environment and isolated test data.

**Files:** `requirements.txt`, `.env.example`, `silicon_registry/settings.py`, `README.md`, `registry/management/commands/seed_data.py`; create `docs/development.md` and `docs/data-migration.md`.

- [ ] Record actual local Python/package/database versions without printing credentials; verify supported version combinations against official documentation before changing pins.
- [ ] Document local startup, required environment variables, migrations, static files, authentication, and an explicitly separate disposable test database.
- [ ] Make seed execution explicitly development-only. Refuse use unless a dedicated opt-in setting is enabled; never reset existing accounts' passwords. Label fixtures as synthetic.
- [ ] Record existing database engine, row counts, migration state, and media location through read-only inspection. Prepare a backup and restore rehearsal on an isolated copy before any schema change.
- [ ] Correct README claims about versions, read-only API behavior, incomplete features, and actual deployment configuration.

**Exit gate:** Another developer can start from documented instructions using synthetic data; seeds cannot modify real accounts by default; a backup can be restored to a separate database.

## Stage 1 — Repair access control and existing data integrity

**Depends on:** Stage 0. **Deliverable:** The existing feature set is safe enough for further development.

**Files:** `registry/api.py`, `registry/serializers.py`, `registry/views.py`, `registry/models.py`, `registry/signals.py`, `registry/admin.py`, `silicon_registry/settings.py`; create `registry/services/moderation.py`, `registry/forms.py`, `registry/tests/test_permissions.py`, `registry/tests/test_moderation.py`, `registry/tests/test_validation.py`. Convert the empty `registry/tests.py` to a test package without retaining a conflicting module.

- [ ] Make public catalog/report/comment API resources read-only as the published contract intends; remove exposed mutating viewset actions. Keep intentional writes in authenticated application routes. Remove email and internal verification metadata from public and nested author serializers.
- [ ] Define a permission table: anonymous reads approved public records; contributors create and manage their own submissions; maintainers review content; administrators manage roles. Enforce this server-side and protect against removing the final administrator.
- [ ] Move report approval/rejection and trust application into one transactional service shared by admin and custom views. Apply a transition once; record actor, reason, old/new state, and a unique event identity. Remove competing score writes from signals and views.
- [ ] Make initial submission default to pending without resetting established moderation decisions on later saves. Reject transitions by unauthorized actors.
- [ ] Validate spec fields with an explicit editable-field allowlist and model field types. Reject attempts to set `id`, relationships, verification flags, or reviewer fields. Validate allowed vote and flag choices and prevent self-voting.
- [ ] Render every existing report type safely, including missing machine/distro and deleted authors. Filter component statistics to approved evidence and include both direct component links and component observations without double counting.
- [ ] Require production secrets, default production debug off, minimize GitHub OAuth permissions, and inspect upload/redirect handling. Verify storage settings against the declared Django version before replacing obsolete configuration.
- [ ] Add regressions for unauthorized mutation, email disclosure, author spoofing, role escalation, repeat approval, repeat penalty, invalid spec fields, null relationships, and pending-report exclusion. Exercise both Django admin and custom moderation actions.

**Exit gate:** A second contributor cannot modify another user's content; public payloads contain no email; low-trust authors' reports can be approved/rejected; duplicate requests do not duplicate trust effects; all valid historical report types render.

## Stage 1B — Establish separate applications and their contract

**Depends on:** Stage 1. **Deliverable:** A real frontend/API integration with working browser authentication.

**Files:** Create `frontend/`, `contracts/openapi.yaml`, `infra/proxy/`; relocate existing Python app to `backend/` in a dedicated change; update deployment roots, CI and local development instructions. Preserve Django app labels and migration history.

- [ ] Scaffold Next.js App Router with strict TypeScript, pinned dependencies, compiled styles, route loading/error states, and a small shared UI component library.
- [ ] Establish fixed same-origin gateway routes for the frontend, Django API, selected allauth headless/browser auth paths, OAuth callbacks, admin, and backend static files.
- [ ] Define OpenAPI and generated frontend types. Standardize list pagination and field-error responses. Backend remains the only source of permission, moderation, and aggregation decisions.
- [ ] Implement session-aware login/logout and one CSRF-protected action through the actual gateway. Remove private fields from all public/nested responses and prove private data is not shared-cacheable.
- [ ] Render one real machine detail page through the API with loading, no-data, not-found, and backend-unavailable states. Verify direct navigation and public page metadata.
- [ ] Restore deliberate narrow API writes with owner/role/state checks as subsequent React flows need them. Stage 1's read-only containment is temporary, not the final frontend contract.

**Exit gate:** Frontend and backend build independently; one public route and authenticated browser flow work against a real isolated backend; API types, proxy forwarding, permissions and CSRF regressions pass.

## Stage 2 — Add precise identity and structured observations

**Depends on:** Stage 1B. **Deliverable:** A migration-safe domain model supporting both whole machines and components.

**Files:** `registry/models.py`, new numbered migrations under `registry/migrations/`, `registry/admin.py`, `registry/serializers.py`; create `registry/services/catalog.py`, `registry/tests/test_catalog.py`, `registry/tests/test_migrations.py`; extend `docs/data-migration.md`.

**Data contract:** Keep `Report` as the stable parent. Introduce machine variant/SKU records, configuration snapshots, hardware aliases/identifiers, a report test environment, and feature observations. An observation records feature, optional component identity, outcome, notes, and linked workaround. Environment records tested date, distro release, kernel, and optional driver/firmware/session context. Unknown optional values remain unknown.

- [ ] Define uniqueness/normalization rules for model names, SKUs, aliases, and hardware IDs. Keep potentially ambiguous matches as merge suggestions; never silently merge them.
- [ ] Support an OEM variant, a custom desktop configuration, or a standalone component as the test subject. Require distro/kernel and tested date for new structured compatibility claims, with an explicit unknown path for imported legacy content.
- [ ] Use outcomes: works out of box, works after workaround, has issues, fails, not tested, not present. Store overall boot/install outcomes separately from component features.
- [ ] Snapshot the configuration at test time so later catalog corrections do not rewrite historical hardware claims. Add validation and database constraints where they can enforce the same invariants.
- [ ] Add schema first, backfill only known information, and preserve original report IDs, URLs, attachments, votes, comments, and moderation state. Map ambiguous legacy statuses conservatively; never infer that legacy WORKING means out-of-box.
- [ ] Compare before/after counts and sampled linked records on a restored copy; keep old fields readable until backfill and new reads are accepted. Document rollback before removing any old field.

**Exit gate:** Two variants of one laptop retain distinct results; a custom PC and standalone Wi-Fi adapter can both be represented; existing URLs and interactions survive migration; unknowns are visible rather than fabricated.

## Stage 3 — Complete contribution and correction workflows

**Depends on:** Stage 2. **Deliverable:** A contributor can add missing hardware and publish useful evidence through moderation.

**Files:** `registry/forms.py`, `registry/views.py`, `registry/urls.py`, `registry/templates/registry/report_submit.html`, `machine_add.html`, `suggest_spec.html`, moderator templates; create `registry/services/submissions.py`, `registry/templates/registry/submission_status.html`, `registry/tests/test_submissions.py`.

- [ ] Implement search/select/propose flows for missing machines, variants, components, and distro releases, with duplicate suggestions and a moderator merge queue.
- [ ] Build a guided form: hardware, Linux environment, feature checklist, fixes/evidence, preview. Keep unknown choices available; show server-side errors without losing entered data.
- [ ] Save a report and all observations atomically. An invalid observation must not leave a partial published report. Keep catalog proposals private until approved.
- [ ] Give authors a submission-status page and drafts. Allow corrections to published content through reviewable revisions; keep the previously approved version visible until its replacement is accepted.
- [ ] Capture source URLs and test notes first. Add file evidence only with size/type limits, private storage for pending material, authorization on downloads, deletion rules, and guidance to remove personal information from logs.
- [ ] Add the missing flag-review workflow and record moderation explanations. Distinguish author-reported evidence from independently reproduced evidence.

**Exit gate:** A new user can propose missing hardware, submit a structured report, receive a correction request, revise it, and see the approved result on both the relevant machine and component pages.

## Stage 4 — Make compatibility results useful for decisions

**Depends on:** Stage 3. **Deliverable:** Visitors can understand evidence and choose relevant hardware or fixes.

**Files:** `registry/views.py`, `registry/api.py`, `registry/serializers.py`, machine/component/distro/search templates and `base.html`; create `registry/services/compatibility.py`, `registry/services/search.py`, `registry/tests/test_compatibility.py`, `registry/tests/test_search.py`.

- [ ] Centralize aggregation so HTML, search cards, and API use identical approved-evidence rules. Count the latest approved observation per contributor/subject/feature/environment in summaries; keep older observations browsable as history.
- [ ] Exclude not-tested/not-present/missing-context observations from success-rate denominators. Show counts alongside percentages; zero evidence displays No data. Separate native operation from operation requiring a workaround.
- [ ] Filter by variant, component, distro release, kernel, and tested date. Surface conflicting observations and age; do not pool incompatible environments into one universal claim.
- [ ] Add exact model/SKU/hardware-ID and alias search before fuzzy fallback. Bound candidates and paginate every public listing. Repair command-palette routes and response parsing, build result elements safely, and preserve filters during navigation.
- [ ] Link fixes to affected hardware and environment, prerequisites, steps, revisions, and reproduction reports. Only a linked successful test counts as reproduction; a helpful vote does not.
- [ ] Add a small side-by-side comparison for selected hardware using the same environment filters. Show missing evidence explicitly instead of ranking it as failure.
- [ ] Preserve legacy medals with their historical meaning. Do not publish an AI score or an unexplained confidence percentage.

**Exit gate:** The same query produces consistent counts in API and UI; unapproved data cannot affect summaries; one old success cannot appear as universal support; users can find the applicable workaround and its supporting reports.

## Stage 5 — Meet usability, performance, and operations requirements

**Depends on:** Stage 4; introduce security and regression checks from Stage 1 onward. **Deliverable:** A reproducible release candidate.

**Files:** `base.html`, public templates, `registry/static/registry/`, settings, deployment configuration, requirements; create `docs/operations.md`, `docs/performance.md`, `.github/workflows/ci.yml`, and focused performance/accessibility checks.

| Quality | Proposed acceptance requirement |
|---|---|
| Privacy | No account email, serial number, or MAC address in public API/evidence by default; account deletion preserves anonymized community content where agreed and removes private profile data |
| Security | Permission matrix covered by automated checks; CSRF protection on session writes; shared limits on authentication/submission/voting/search across worker processes; configured upload limits |
| Performance | Initial target: p95 warm search/detail response <=2 seconds at 10 concurrent readers on a synthetic dataset of 5,000 catalog subjects and 20,000 reports; record host/resources, errors, and cold-start times separately |
| Integrity | Approval, vote, and moderation operations remain correct under duplicate and concurrent requests; published summaries use approved data only |
| Recovery | Proposed recovery targets: <=24 hours of data loss and <=4 hours to restore; prove a restore of database plus evidence files in an isolated environment |
| Accessibility | Core browse/contribute/moderate flows usable at 360 CSS pixels and by keyboard; visible focus, labeled inputs, text status labels, clear form errors, reduced-motion behavior |
| Cost | Core application has a configuration requiring no paid API or subscription; record free-plan quotas, exhaustion behavior, and export/redeployment steps |
| Maintainability | Focused regression suite, migration checks, reproducible dependency/build process, deployment instructions, and a documented public API contract |

These numbers are proposed release targets, not measured performance or guaranteed hosting service levels. If free hosting misses them, measure the cause and revise capacity/scope explicitly before promising availability.

- [ ] Complete the React product UI cutover using compiled and pinned frontend assets. Retire public Django templates, HTMX, inline scripts, and legacy partial/JSON endpoints only after their replacement routes pass parity checks. Preserve internal Django admin and its assets.
- [ ] Fix query growth with pagination, bounded fuzzy candidates, appropriate indexes, and prefetching. Validate against the stated dataset before introducing an external search service or cache.
- [ ] Set up shared request limits, persistent evidence storage, safe logs, error monitoring, health checks, backups, and an export/restore runbook using free options whose current terms have been verified.
- [ ] Choose one documented deployment path and one supported database engine. Verify current student benefits and free-host terms at deployment time; an expiring credit is an optional development benefit, not permanent operating capacity.
- [ ] Run the focused regression suite, migration checks, production configuration checks, and browser journeys. Exercise actual desktop/mobile layouts and keyboard navigation, including unauthenticated and empty/error states.

**Exit gate:** Recorded results satisfy the chosen targets, a restored copy works, and deployment/rollback can be followed from the runbook without hidden manual steps.

## Stage 6 — Run a small evidence-based pilot

**Depends on:** Stage 5. **Deliverable:** A useful public pilot with real reports and a sustainable moderation process.

**Files:** `README.md`, `docs/operations.md`; create `docs/pilot.md` and update product templates based on recorded findings.

- [ ] Start with a manageable set of laptops and Wi-Fi/GPU components. Import manufacturer facts only with source/provenance and permitted reuse; never convert spec sheets into compatibility reports.
- [ ] Keep demo records out of live statistics. Label imported reports with origin, tested environment, date, and evidence level.
- [ ] Recruit a small pilot group and observe whether they can find hardware, interpret unknowns, submit reports, and locate a matching fix without guidance.
- [ ] Measure submission completion, duplicate proposals, search queries with no result, review backlog, corrections, and independent reproductions. Review failures rather than optimizing vanity account counts.
- [ ] Confirm moderator coverage, publishing rules, correction handling, data export, and a useful starter catalog before wider launch.

**Exit gate:** Real contributors complete the full workflow; visitors correctly distinguish tested compatibility from unknown status; review backlog is manageable; no unresolved critical access-control or data-loss issue remains.

## Stage 7 — Expand only from pilot evidence

**Depends on:** Stage 6. **Deliverable:** A prioritized next-release backlog.

Candidate investments and their triggers:

- Privacy-preserving hardware import: users repeatedly struggle to identify chips; require a local preview and explicit confirmation before upload.
- Notifications or saved hardware: users return to check the same unresolved component; prefer inexpensive in-app notifications first.
- Help groups: repeated issues cannot be handled through linked reports, fixes, and comments; define moderator workload before adding chat.
- Benchmarks: users submit comparable, reproducible measurements under a defined protocol; keep performance separate from compatibility outcomes.
- AI assistance: sufficient reviewed data and an evaluation set exist; restrict early use to suggested duplicates or summaries with source links and human confirmation. Never invent compatibility evidence.
- Additional API writes/integrations: an actual client needs them; design explicit scopes, ownership, revision semantics, and limits before exposing mutations.

## Execution and review policy

Stages run in dependency order: 0 -> 1 -> 1B -> 2 -> 3 -> 4 -> 5 -> 6 -> 7. Each stage produces independently reviewable work. Before coding a stage, expand its tasks into a focused implementation plan with exact interfaces, regression fixtures, migration details, and commands using the environment established in Stage 0. Do not attempt a single schema/UI/security rewrite. The separated system design governs all frontend/backend boundary decisions.

Use this cycle per task: reproduce the stated failure on isolated data, add a meaningful regression, implement the smallest coherent change, run its checks, inspect the diff, and commit a reviewable unit when authorized. Do not apply migrations or publish the site merely because a planning checkbox exists.

Broad estimated dates would be guesses before the local baseline and data migration rehearsal. Track exit gates and completed user journeys; estimate the next stage after observing actual work in the preceding stage.

## Review coverage

| Product requirement | Delivery stage |
|---|---|
| Secure existing functionality and protect private data | 0, 1 |
| Separate React frontend, API contract, session integration | 1B, then 3–5 |
| Exact laptop variants, custom PCs, standalone components | 2 |
| Public additions, structured tests, evidence, corrections | 3 |
| Trustworthy summaries, search, comparisons, applicable fixes | 4 |
| Performance, accessibility, recovery, free operations | 5 |
| Real data, community adoption, moderator capacity | 6 |
| Help groups, benchmarks, automation, AI if justified | 7 |

Self-review: All previously discussed core requirements have a stage and exit gate. The earlier blanket report replacement was refined to preserve component-only use cases and historical data. No automatic compatibility inference, unverified free-host promise, or production execution is implied by this roadmap.

Reference points for execution: [GitHub Student Developer Pack](https://education.github.com/pack/), [DRF permission policies](https://www.django-rest-framework.org/api-guide/permissions/), and the official documentation matching the repository's declared dependency versions. Recheck changing offers and version support before implementation decisions.
