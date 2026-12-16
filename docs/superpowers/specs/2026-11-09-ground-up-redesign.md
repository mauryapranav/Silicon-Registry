# Silicon Registry: ground-up redesign

Status: approved for layer-by-layer implementation on 2026-11-10. Design date: 2026-11-09.
Scope: product requirements, frontend, backend, evidence model, migration and operations. Implementation progress and actual test evidence are recorded in [the rebuild ledger](../../operations/rebuild-progress.md). Original audit findings were source-traced. Confidence: high in identified code paths; medium in sizing and proposed operating targets.

This is the authoritative synthesis of the earlier [system design](../plans/2026-11-04-separated-system-design.md) and [roadmap](../plans/2026-11-04-silicon-registry-roadmap.md). If they conflict, use this specification and its [implementation stages](../plans/2026-11-09-redesign-delivery-plan.md).

## 1. Problems to fix before expansion

| Priority | Source evidence | Consequence | Required replacement |
|---|---|---|---|
| P0 | `registry/api.py:50`, `serializers.py:89`: authenticated writes without ownership; writable author | Another member can alter/delete reports | Deny unsafe legacy writes; explicit owner/reviewer commands |
| P0 | Public UserSerializer includes email | Personal information exposed through nested API responses | Separate public identity from private account serializer |
| P0 | `models.py:393`, `views.py:765`, `admin.py:48` have conflicting approval writers | Approval can revert to pending while awarding points | One transactional review operation |
| P0 | `signals.py:6` and moderator trust view both apply penalties | Duplicate and racing trust changes | Unique-cause ledger, one application path |
| P0 | `views.py` moderator role assignment and raw spec field mutation | Role escalation and arbitrary permitted-object mutation | Admin-only role assignment; typed allowlisted proposals |
| P1 | `views.py:347` counts unpublished component observations | Public summaries include rejected/private evidence | One published-evidence query policy |
| P1 | Report detail assumes both machine/distro; component reports can be omitted | Valid records crash or disappear | Explicit subject variants and nullable-safe rendering |
| P1 | Form cannot express feature observations/evidence; catalog entry is closed | Core contribution journey is incomplete | Search/select/propose plus saved draft workflow |
| P1 | No meaningful automated tests; seed command resets known passwords | Regressions and unsafe operational behavior | Isolated test database; explicit development-only fixtures |
| P2 | Python-wide fuzzy scans, oversized template/CSS, CDN runtime assets | Poor scaling, consistency and maintainability | Indexed PostgreSQL search and compiled frontend assets |

Deployment hardening includes required secrets, DEBUG off, minimal GitHub scopes, validated storage configuration, upload limits and no demo-password seeding in production. Verify behavior on the selected dependency versions before claiming these fixes work.

## 2. Product thesis and scope

Answer: "Does this exact hardware feature work with my Linux environment, according to whose evidence, tested when?" A laptop model alone is insufficient: SKU, Wi-Fi chip, firmware, kernel and distribution can change results. The registry records observations rather than promising certification.

Primary users: a buyer comparing hardware, an owner troubleshooting a feature, a contributor recording an actual test, and a moderator checking evidence and identity. Initial scope is Linux compatibility for laptops, custom desktops and standalone PC components. Hardware procurement prices, electrical build compatibility and general OS benchmarking are separate products and deferred.

Keep: existing stable report identifiers, community records, catalog knowledge, Django authentication/admin capability, PostgreSQL, useful moderation concepts and provenance. Replace: public templates/HTMX, mutable publication, rating-first summaries, implicit model/signal workflow rules, permissive CRUD, unsafe specification mutation and terminal-style UI as the primary interface.

Do not delete historical data merely because the new model is cleaner. Keep historical medals as original labels; never infer feature outcomes or Linux versions from them.

## 3. Functional requirements

| Journey | Required behavior | Acceptance example |
|---|---|---|
| Discover | Search manufacturer/model/SKU/chip and known aliases; URL-backed filters and pagination | A chip alias finds the correct component without a Python scan of every row |
| Inspect | Distinguish exact variants, configurations, environment, features and evidence age | Same laptop with two Wi-Fi chips does not receive one unexplained verdict |
| Compare | Compare up to three subjects with aligned feature rows | Missing results say "No evidence", not failure |
| Contribute | Three subject choices; partial private drafts; environment; observations; evidence; preview | Standalone adapter report needs no laptop record |
| Extend catalog | Propose missing hardware/distro/variant inline with duplicate suggestions | User can save and submit a report while proposal resolution is pending |
| Correct | Start a new draft from a submitted or published revision | Pending changes leave the approved version public |
| Review | Complete evidence, identity issues, revision difference, reason and audited decision | Retrying approval cannot publish twice or award twice |
| Discuss | Report comments, flags and revision-linked workaround references | Comments cannot certify hardware or change evidence outcomes |
| Account | Own drafts/status/history, session recovery, privacy controls | Expired login preserves unsent input for an explicit retry |
| Operate | Health, structured logs, backups, restore procedure, safe moderation | A restore is rehearsed before public cutover |

Defer chat/help groups, social feeds, leaderboards, AI verdicts, automatic hardware probing, broad benchmark hosting, recommendation models and public bulk imports. They consume moderation or infrastructure before evidence quality is proven.

## 4. Architecture and stack

Frontend/backend separation is a choice, not a definition of a modern website. Here it serves reusable API contracts and an interactive contribution UI. The cost is two runtimes and authentication/cache integration. Keep one backend deployment; microservices have no demonstrated benefit here.

```mermaid
flowchart TD
  Browser --> Gateway[Same-origin HTTPS gateway]
  Gateway -->|pages and assets| Next[Next.js frontend]
  Gateway -->|API, auth, admin| Django[Django / DRF backend]
  Next -->|public API reads| Django
  Django --> PostgreSQL
  Django --> Evidence[Private persistent evidence storage]
```

| Area | Decision | Version policy |
|---|---|---|
| Frontend | Next.js App Router, React, strict TypeScript | Next 16 baseline; pin compatible React and supported Node at scaffold after advisory check |
| UI | Compiled Tailwind, semantic HTML, small shared accessible primitives | Lock exact versions; no runtime CSS CDN or `@latest` imports |
| Backend | Django + DRF | Existing pins Django 6.0.3 / DRF 3.17.0 are audit baseline, not a recommendation to freeze indefinitely |
| Auth | Django sessions + allauth headless | Existing allauth 65.15.0; verify installed API or upgrade deliberately |
| Storage | PostgreSQL, persistent local evidence for first deployment | Select and pin supported PostgreSQL major at baseline; test actual PostgreSQL semantics |
| Contract | Generated OpenAPI and TypeScript client types | Select compatible schema generator in scaffold; commit contract and generated types |
| Validation | Django tests, frontend type/lint checks, Playwright and axe checks | Versions pinned when introduced |

Python 3.12 is the existing deployment baseline; inspected local Python was 3.12.10 and Node 24.13.0. Do not mix runtime upgrades with a folder move. No exact new dependency version is approved merely by this document.

```text
frontend/
  src/app/                 routes, layouts, loading/error states
  src/features/            catalog, contributions, moderation, comparison
  src/components/ui/       small shared primitives
  src/lib/api/             generated types and transport
backend/
  config/                  settings, routes, deployment entrypoints
  registry/                retained Django app label and migration history
    catalog/               matching, aliases, typed proposals
    contributions/         draft, revision, review operations
    compatibility/         public evidence selection and summaries
    community/             comments, flags, trust ledger
  tests/
contracts/openapi.yaml
infra/                     local PostgreSQL, gateway, deployment examples
docs/                      decisions, design, operations
```

Initially these are internal modules within the existing Django app, not new Django app labels. Preserve migration imports, model labels, content types, generic Vote/Flag relations and AUTH_USER_MODEL. Move physical folders in a separate validated batch. Django owns all database access; Next must not import ORM models or reproduce moderation/summary logic.

Public catalog/report pages render on the server. Small client components own filtering controls, comparison and contribution forms. Fetch independent public resources concurrently. Private account/moderation responses must never enter shared page/data caches. Default public reads to uncached for the pilot; add bounded caching only with tested publication/retraction invalidation. Private responses use no-store.

Same-origin gateway routes fixed prefixes to the backend, including the selected allauth routes and OAuth callbacks. Django owns HttpOnly secure session cookies and CSRF validation; allow a readable CSRF token where the framework requires it. Do not put credentials in browser storage. Validate CSRF on login/logout and every unsafe request, including anonymous login flows. Restrict return URLs, remove repository OAuth access, and test session expiry and revocation. Public server rendering must not forward arbitrary user headers to an arbitrary upstream.

## 5. Evidence model

| Entity | Responsibility |
|---|---|
| HardwareModel / Variant / Alias | Canonical identity, exact SKU differences, searchable names; archive rather than cascade-delete |
| Component / ConfigurationItem | Chip/part identity and installed instances; permits two GPUs or multiple adapters |
| Report | Permanent record ID, author reference, stable pseudonymous contributor key, published revision pointer |
| Draft | One active editable document, owner, base revision, version counter |
| Revision | Immutable submitted snapshot, schema version, provenance and parent revision |
| TestEnvironment | Snapshot of distro release, kernel, test date and optional drivers/firmware/session |
| Observation | Feature + component instance + outcome + notes/workaround/evidence |
| EvidenceAsset | Owner, checksum, size/type, storage reference and access/publication state |
| ReviewDecision | Immutable actor, revision, verdict, reason, timestamp and operation key |
| TrustEvent | Unique policy cause and signed change; no signal side effects |
| CatalogProposal | Typed proposed identity/spec changes and explicit resolution history |

A revision stores a complete snapshot, not an event stream requiring replay. Keep structured observations queryable with foreign keys to revision; snapshot display names/configuration values so catalog edits cannot rewrite history. New report subjects are OEM variant, custom desktop configuration or standalone component. Preserve all five existing legacy report types with explicit provenance even where they cannot map cleanly; do not force ambiguous legacy records into a false subject.

New submissions require distro release, actual tested kernel and test date not in the future. Optional facts remain unknown. Drafts can be incomplete. Legacy missing fields remain unknown and exclude the record from filters requiring those facts. New catalog proposals may be referenced at submission; publication waits for identity resolution where ambiguity prevents indexing.

Outcomes: works out of box, works after workaround, issues, fails, not tested, not present. No default success. Features vary by category: Wi-Fi connection, Bluetooth, suspend/resume, audio, graphics acceleration, external display and boot/install where applicable. A feature definition can evolve, but a submitted snapshot retains its version.

Public summaries use current published revisions only. Deduplicate the same contributor/subject/feature/exact-known-environment key, taking newest tested date, then submitted timestamp, then revision ID. Environment key includes distro release, kernel and supplied relevant driver/firmware/session fields; unknown is never equal to a known value. Across environments, present groups and counts rather than a universal score. Preserve anonymous historical contributor keys after account deletion so unrelated deleted accounts do not merge.

For component-specific observations, the selection key additionally includes canonical component identity and its stable configuration slot/instance. Two adapters are retained separately; they do not create two independent contributors. Hardware-level summaries show component/slot subgroups rather than collapsing conflicting device results into one feature verdict. Standalone-component aggregation preserves distinct host configurations as context groups. Display observation count separately from contributor count. A corrected configuration uses explicitly mapped stable slots; uncertain legacy slots stay separate and marked unknown rather than guessed.

Only moderators or administrators may accept, merge or reject catalog proposals; contributors may edit their own unsubmitted proposal or submit a correction. Resolution records a separate audited mapping from proposal to canonical identity without editing the revision snapshot. Label/alias corrections can update this mapping; changing the actual tested hardware requires a new contributor revision and review. An identity remap affecting published results triggers summary recomputation and an audit entry. A proposal cannot be approved by its own submitter. Admin-only role rules apply to catalog moderators too.

Show result counts, independent contributor count, latest/oldest test dates, missing context and disagreement. Not-tested and not-present are separate from tested outcomes. No evidence is unknown. No percentage or confidence score in v1: thresholds would pretend to know more than the sample supports. A "tested within 180 days" filter is a recency convenience, not a claim that older hardware stops working. Approved means reviewed content, not independent reproduction.

## 6. Lifecycle: choice after three independent designs

| Alternative | Benefit | Main cost | Decision |
|---|---|---|---|
| Three-entry command module | Small transport surface; central invariants | Generic execute dispatcher obscures operations | Keep transactional discipline, not dispatcher |
| Branching revision workspace | Multiple drafts, rebasing, separate approval/publication | Merge/conflict UI and many states without a real initial caller | Defer branches; retain immutable history |
| Guided contribution workflow | Matches the main user journey; hides coordinated writes | Larger document saves and coarse conflicts | Select with one active draft/pending revision |

Named operations: `open_draft`, `save_draft`, `preview`, `submit`, `decide`; public reads and summaries are separate query functions. Methods accept actor and typed input, never trust an author/state/score supplied by the client. Adapters are DRF and internal admin, both calling the same operations.

```text
Private draft --submit--> Immutable pending revision --approve--> Published revision
                                          |--reject--> Retained private revision
Published revision --start correction--> Private draft (old publication stays visible)
```

One active draft or pending revision per report. Rejected content can seed a new draft. Whole-document saves validate structure and input bounds and require expected version; stale writes return 409 without silently overwriting. Preview is a derived view of the saved version; submit takes that version and revalidates everything, so a separate preview token is unnecessary. Submission freezes snapshot and evidence references atomically.

Review rejects self-review. Reviewer must have explicit moderation capability; only administrators assign roles. Decision is approve or reject with reason. Lock the revision/report, check pending state, create one decision, change publication and apply the one eligible trust cause in a single database transaction. Approval of an edit replaces the public pointer; rejection leaves prior publication intact. Approval reward policy for v1: at most one +1 event per report's first publication, never per edit/retry. Existing trust totals become documented legacy opening balances after reconciliation, not recomputed invented history. Trust does not auto-publish or grant permissions.

Request operation keys are scoped to actor and operation, stored with payload hash and result. Matching retries return the result; different payload reusing the key returns 409. Business uniqueness constraints still protect decisions/rewards after any idempotency record expiry. No external network call inside publication transaction.

Owner may discard an unsubmitted draft. Pending withdrawal and public retraction are explicit audited operations, not generic DELETE. Retraction immediately removes that report from public reads and summaries; no automatic fallback to an older revision. Moderators can retract for abuse/privacy, with reason. Retained private history is visible only to authorized staff/owner subject to retention policy. Comments on a retracted record are also hidden. Legal erasure requests are manual administrative processes with documented backup expiry; never promise immutable storage overrides deletion obligations.

Evidence v1: optional text and PNG/JPEG/WebP only, 5 files per revision, 5 MiB each, 25 MiB total. Reject SVG/HTML/executables/archives. Validate actual file signatures; re-encode images to remove metadata; escape text and render as text. Draft/pending assets require owner/reviewer authorization. Public downloads derive authorization from the owning current publication, not an unprotected permanent bucket URL. Acknowledge potential serial numbers/hostnames before upload and offer deletion before submit. Remove abandoned unreferenced uploads after 7 days; retain submitted evidence until its record is purged under the documented retention process. No logs containing raw uploaded content or session secrets.

## 7. API contract and permissions

Proposed application paths, not claims about allauth's installed endpoints:

| Method and path | Meaning | Access |
|---|---|---|
| GET `/api/v1/catalog/search` | Bounded search; page size 20, maximum 100 | Public |
| GET `/api/v1/hardware/{id}` | Identity, variants, evidence groups | Public |
| GET `/api/v1/reports/{id}` | Current publication only | Public, unavailable otherwise |
| POST `/api/v1/drafts` | Create or begin correction | Authenticated owner |
| GET/PUT `/api/v1/drafts/{id}` | Read/save bounded document | Owner only |
| GET `/api/v1/drafts/{id}/preview` | Exact saved draft preview | Owner |
| POST `/api/v1/drafts/{id}/submit` | Freeze expected version | Owner |
| POST `/api/v1/catalog/proposals` | Typed identity/spec proposal | Authenticated |
| POST `/api/v1/evidence` | Controlled upload | Authenticated, quota checked |
| GET `/api/v1/me/contributions` | Own status and private revisions | Owner |
| GET `/api/v1/moderation/queue` | Pending immutable submissions | Moderator |
| POST `/api/v1/revisions/{id}/decision` | One audited final decision | Eligible moderator |
| POST `/api/v1/reports/{id}/retract` | Hide public record and evidence | Owner or moderator, reason |

Add withdrawal/draft discard and evidence-download endpoints in the schema before implementing those journeys. No generic writable report endpoint survives cutover. Public identity includes display name and safe profile identifier, never email. Owner cannot set trust, publication, reviewer or verified state. Filter querysets as well as checking individual objects; inaccessible private records return 404. Public lists never leak private counts.

Error envelope: `{code, message, field_errors, request_id}` with stable codes. 400 invalid input; 401/403 according to the pinned authentication adapter's documented behavior; 403 forbidden/CSRF; 404 absent/private; 409 stale version/already decided/idempotency conflict; 413 upload too large; 429 limited; 503 transient unavailable. Frontend handles expired session distinctly from insufficient permission, rather than assuming every 403 means logout. Responses include allowed actions for presentation, but backend rechecks authority.

Limits: title 160 characters, narrative 20,000, at most 100 observations and 50 configuration items per draft, JSON body 256 KiB. Reject unknown privileged fields. Request throttling and account quotas must have shared enforcement across backend workers; gateway body limits protect parser memory. Define deployment rate values from pilot measurements rather than silently relying on process-local counters.

## 8. Frontend design

Visual thesis: a readable hardware field guide centered on evidence tables. Search and useful facts occupy the first screen. No marketing hero, decorative dashboard counters, terminal commands as navigation, floating card grids or fabricated activity.

Palette: canvas `#F6F5F1`, surface `#FFFFFF`, text `#172523`, muted text `#53635F`, border `#D6DED9`, accent `#12624A`. Outcomes use text and icons as well as color; semantic error/warning colors must pass contrast checks. System sans for interface, system monospace only for chip IDs/kernel versions. Body 16px minimum; readable line length; tabular numbers for comparisons. Spacing scale 4/8/12/16/24/32/48; square-to-small-radius surfaces and restrained borders. Light-first, optional dark theme after equivalent contrast validation.

```text
Silicon Registry       Hardware    Compare    Contribute       Account
Find hardware tested on Linux
[ Manufacturer, model, chip or SKU                         Search ]
Type [All]  Distribution [Any]  Kernel [Any]  Test date [Any]
Hardware / exact variant      Evidence and limitations       Last tested
<search results with genuine counts, or explicit empty state>

Hardware detail
Model name / selected variant             [Compare] [Add report]
Configuration and identifiers
Environment filters
Feature             Works / workaround / issues / fails      Contributors
Wi-Fi               <actual counts or no evidence>            <actual count>
Suspend/resume      <actual counts or no evidence>            <actual count>
Reports with test context, dates, evidence and limitations
```

Public routes: `/`, `/hardware`, `/hardware/{id}/{slug}`, `/components/{id}/{slug}`, `/compare`, `/reports/{id}`. Preserve historical routes through tested redirects; numeric IDs are authoritative and changed slugs redirect canonically. Private routes: `/contribute`, `/drafts/{id}`, `/account/contributions`, `/moderation`. Auth routes map to the verified backend contract.

Contribution sections: Hardware → Linux environment → Feature results → Evidence/fixes → Preview. Sections guide rather than block saving. Show last confirmed server save, unsaved state and actionable field errors. Do not display "Saved" on network failure. Keep unsent changes in memory; avoid persisting sensitive report content to browser storage by default. Warn before leaving with unsaved edits; session recovery retries after explicit login. Keyboard users can reach every section and error summary.

Mobile: single-column controls, feature rows become labeled lists, comparison uses an explicitly labeled scroll region where necessary; no whole-page overflow. Preserve context/units when collapsing columns. Minimum 44px interaction targets as a design target. Focus remains visible and unobscured; use semantic links/buttons, skip link, accessible names, native labels and reduced-motion support. Error/empty/loading/no-permission/stale-conflict states are designed for every journey. Filter state lives in the URL. No motion needed beyond brief state transitions.

Moderation workspace: queue at left on wide screens; selected immutable submission, unresolved identity warnings and revision differences in main pane; decision controls after evidence. On small screens, queue/detail become separate routes. Approval controls cannot bypass unresolved identity or evidence validation. Never make trust score a substitute for reading evidence.

## 9. Non-functional acceptance targets

Targets are proposed budgets, not measured current performance or availability promises.

| Area | Release gate |
|---|---|
| Correctness | Ownership/role/privacy matrix, retry and concurrent-review tests pass on isolated PostgreSQL |
| Accessibility | WCAG 2.2 AA target; keyboard/manual screen-reader smoke plus automated checks on core journeys; zero known serious/critical automated violations |
| Responsiveness | 360px through desktop, 200% zoom, long identifiers and error text remain usable |
| Performance | Pilot catalog/search API warm p95 under 500ms at 10 concurrent clients over 10,000 synthetic reports; disclose hardware and dataset |
| Browser performance | Target p75 LCP ≤2.5s, INP ≤200ms, CLS ≤0.1; lab results are proxies until enough field traffic exists |
| Bounded cost | Indexed/paginated reads; verify query plans and query counts; no whole-table application fuzzy scan |
| Security | No exposed private fields/assets, unsafe HTML, cross-user writes, unsafe role changes or secrets in logs |
| Recovery | Daily database/evidence backup; initial RPO 24h/RTO 4h targets validated by a timed restore; restore includes evidence references |
| Operations | Readiness checks DB separately from process liveness; request IDs, sanitized errors, disk/backup failure alerts |
| Maintainability | API contract diff and generated types checked in CI; meaningful workflow tests rather than implementation-mirroring tests |
| Portability | Local launch without paid credentials; database/media export; no required provider-specific runtime |

No uptime SLA is promised on a free pilot. Evidence storage and backup capacity must be proven before enabling uploads publicly. If no persistent free hosting can meet them, launch read-only or locally rather than lose uploaded data.

## 10. Free tools and deployment

All selected core software is available without a paid software subscription. Local development is the guaranteed zero-subscription baseline. Use existing computer resources, PostgreSQL, Node, Python and an open-source gateway; container tooling is optional. A publicly hosted always-on service consumes compute/storage and is not guaranteed permanently free merely because the code is free.

The GitHub Student Developer Pack was checked on 2026-11-09. Prefer available student development and testing benefits, including Codespaces and browser-testing offers where eligible. Confirm each benefit's current allowance and expiration before deployment; no paid overage or card-required upgrade is authorized by this plan. Use student cloud credits only as optional, expiring capacity with an export/exit plan. No monthly INR price is claimed because no paid plan is selected.

Initial deploy shape: one host running gateway, Next and Django, with persistent PostgreSQL and media, plus an independent backup destination. A host choice remains an operational gate because credentials, available credit and persistent capacity have not been verified. Splitting between providers is optional only if same-origin routing, cookie behavior and cost limits pass the same gates. No Redis, Kafka, Elasticsearch or paid AI API in v1. PostgreSQL search and synchronous transactional workflows first; introduce background processing only after an actual slow operation is measured.

## 11. Migration rules

Take a verified database/media backup before write migrations. First capture schema, row counts, IDs, generic relation targets and real malformed/ambiguous records using a read-only inventory. Never run the existing mutation-oriented backend_test.py on configured data. Never print secrets or private report content in inventory logs.

Add new tables/fields; preserve legacy columns. Backfill each report idempotently with a unique source identifier and original provenance. Approved legacy rows get a legacy publication marker, not an invented reviewer decision. Pending/rejected rows remain private. Ambiguous report types and missing environments appear in a reconciliation report, never guessed. Compare counts, content hashes, orphan relations and representative records before switching reads.

Install a write-maintenance window for final backfill/cutover. Route every writer through the new workflow before reopening writes; avoid bidirectional dual-write machinery. Keep a release flag for read routing and disable old writes permanently when new writes begin. Before new writes, rollback can restore old code/schema-compatible reads. After new writes, rollback is to the prior compatible new-workflow release or read-only mode, not the unsafe old writers. A destructive restore requires preserving/reconciling writes after the snapshot.

Retain old schema through pilot and two verified backup/restore cycles; removal is a separate reviewed destructive migration. Preserve legacy URL redirects and admin capability. Remove HTMX/public templates only after search/detail/contribute/account/moderation equivalents and auth journeys pass. Keep Django admin as internal infrastructure.

## 12. Decisions left to implementation

Builder may choose compatible exact package versions, component filenames, schema generator and gateway implementation after verification. Builder may not silently change ownership rules, legacy provenance, publication semantics, free-only requirement or introduce paid infrastructure. Real dataset anomalies and hosting capacity must be measured in their stages; these are explicit gates, not assumed successes.

## Sources and skill application

Checked 2026-11-09: [Next server/client boundaries](https://nextjs.org/docs/app/getting-started/server-and-client-components), [DRF permissions](https://www.django-rest-framework.org/api-guide/permissions/), [allauth headless](https://docs.allauth.org/en/latest/headless/index.html), [GitHub Student Pack](https://education.github.com/pack), [web interface review checklist](https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/command.md). These support framework/offer checks; requirements and budgets above are project decisions, not source claims.

Applied Superpowers brainstorming and builder review, create-plan's planning discipline, local migration batches from codebase-migrate, frontend-design/frontend-skill, relevant React performance rules, web-design-guidelines, architecture deep-module review, three independent design-it-twice alternatives, and the ADR structure. No Composio remote issue/PR automation is required. Installation provenance is recorded separately.

## Design verification record

2026-11-09: three independent read-only architecture alternatives were compared. A fresh builder review identified component-instance counting and catalog-resolution authority as material gaps. Section 5 was amended; the reviewer rechecked and reported "Nothing important left." This validates planning completeness, not implementation correctness.

Local checks verified Markdown links, HTML local links and Markdown trailing whitespace. Application source and dependencies are unchanged. No runtime, migration, accessibility or performance tests of the proposed system have run. The architecture HTML is a static report, not an implemented or browser-verified frontend.
