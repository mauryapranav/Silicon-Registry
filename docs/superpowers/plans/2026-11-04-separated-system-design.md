# Silicon Registry: Separate Frontend and Backend System Design

> Updated synthesis: use the [2026-11-09 design](../specs/2026-11-09-ground-up-redesign.md) and [delivery plan](2026-11-09-redesign-delivery-plan.md) where they refine this earlier proposal.

**Status:** Proposed architecture following the user's explicit decision to leave the Django-template/HTMX product UI. Design only; no application migration has been executed.
**Date:** 2026-11-04
**Companion:** [Staged delivery roadmap](2026-11-04-silicon-registry-roadmap.md)

## 1. Decision and tradeoffs

Build an independent Next.js frontend and Django REST Framework backend, with PostgreSQL owned exclusively by Django. Store them in a single repository so API and UI changes can be reviewed together. Release them independently using a versioned contract. Remove HTMX and public Django templates after equivalent React journeys pass migration gates.

Frontend/backend separation is an architecture choice, not a rule that defines a modern website. It gives this project reusable API boundaries, a component UI, and independent development workflows. Its strongest drawback is operating two runtimes and maintaining an API contract, authentication integration, and cache consistency. The user's preference for a separate frontend changes the earlier recommendation to retain HTMX.

The backend remains one modular application. Splitting it into independently deployed microservices would add distributed transactions and operating overhead without an identified requirement. Django admin remains an internal operations tool; it does not serve the public product experience.

## 2. Stack and version policy

| Layer | Selection | Responsibility |
|---|---|---|
| Public frontend | Next.js App Router, React, TypeScript strict mode | Routes, rendered HTML, metadata, interactive forms, comparison and search UI |
| Styling | Compiled Tailwind CSS and a small shared component library | Design tokens, responsive layouts, keyboard/focus behavior; remove runtime CSS CDN |
| API | Python, Django, DRF | Validation, authorization, catalog, reports, moderation, aggregation |
| Authentication | Django sessions and django-allauth headless browser integration | Account lifecycle, GitHub OAuth, session revocation |
| Database | PostgreSQL | Community records, audit history, sessions, transactional state |
| Contract | OpenAPI document plus generated TypeScript types | API shape, error models, pagination, compatibility checks |
| Edge routing | Reverse proxy with fixed routing destinations | HTTPS, same-origin path routing, request limits |
| Evidence | Persistent file/object storage behind authorization rules | Private pending evidence, approved downloads, retention |

Existing pins are Python 3.12 deployment configuration, Django 6.0.3, DRF 3.17.0, and allauth 65.15.0. Frontend baseline is the Next.js 16 App Router documentation consulted for this design. Use the compatible React release selected by the scaffold and a supported Node LTS; lock exact versions at scaffold time after checking compatibility and advisories. Do not assume current allauth headless documentation exactly matches the older repository pin. Pick an OpenAPI schema version supported by both generator and client tooling rather than blindly adopting the newest specification.

Next.js is selected because public hardware/report pages benefit from server-rendered content and metadata while contribution flows need rich interaction. A static React application would reduce hosting complexity but would require a separate decision about rendering/indexing new catalog pages. The chosen design requires a Node rendering runtime; static export is not an equivalent deployment for it.

## 3. Runtime architecture

```mermaid
flowchart TD
    B[Browser] --> E[Single public HTTPS origin / edge router]
    E -->|Pages and frontend assets| F[Next.js frontend]
    E -->|/api/v1 and auth paths| A[Django + DRF backend]
    E -->|/admin restricted operations| A
    F -->|HTTP API: public rendering| A
    A --> D[(PostgreSQL)]
    A --> S[Persistent evidence storage]
```

Public paths `/api/v1/*`, configured allauth headless paths, OAuth start/callback paths, backend static assets, and `/admin/*` route to Django. Product pages and Next.js assets route to Next.js. Preserve public machine/component/report URLs during migration. Auth paths must be taken from the selected allauth version and included explicitly in the proxy configuration; they are not guessed application endpoints.

The browser uses relative URLs under its public origin. Server rendering uses a fixed internal backend URL. The frontend server never connects to PostgreSQL and never stores a second identity database. The proxy must forward method, body, cookies, Set-Cookie headers, original host/origin, and trusted HTTPS information correctly. It must not accept an arbitrary destination URL from users.

Local development uses the same routing pattern through a development gateway. Direct service ports may exist for diagnostics, but browser auth tests must use the shared origin. Separate processes do not require separate browser origins.

## 4. Repository boundaries

```text
frontend/
  src/app/                   # routes, layouts, metadata, loading/error boundaries
  src/features/catalog/      # machines, variants, components, distro pages
  src/features/reports/      # submit, evidence, revisions, report details
  src/features/moderation/   # queues and review controls
  src/components/ui/         # shared accessible controls and design tokens
  src/lib/api/               # HTTP client, generated types, error mapping
  src/lib/auth/              # browser session integration; no authority decisions
  tests/                     # components and integrated browser journeys
  package.json
backend/
  manage.py
  silicon_registry/          # settings and top-level routing
  registry/                  # preserve Django app label and existing migration lineage
    models.py
    migrations/
    api/                     # serializers, endpoint handlers, permission classes
    services/                # transactions and business operations
    selectors/               # shared read queries and summary calculations
    tests/
contracts/
  openapi.yaml               # generated/version-controlled backend contract
infra/
  proxy/                     # explicit route and header forwarding rules
docs/
  development.md
  operations.md
  architecture/
```

These are target paths, not existing files. First secure existing code at its current paths. Then relocate backend files in a dedicated change, updating commands, environment-file resolution, BASE_DIR-dependent storage/static paths, deployment roots, and CI. Preserve `registry` app label and migration dependencies. Convert `registry/api.py` into a package in a separate reviewable change, without leaving both a module and package of the same name. No cross-language imports or frontend imports of Python internals.

## 5. Frontend behavior and UI organization

- Public discovery: homepage with useful search, machine/component listings, model and variant detail, distro detail, and report detail. Use server rendering for public content and metadata. Use client components for selectors, comparisons, votes, and forms. Keep interactive boundaries small.
- Contribution: a guided flow for subject/configuration, environment, feature outcomes, evidence, and preview. Save drafts through the API; never make browser storage the only copy of a long report. Preserve form input on field errors and expired-session recovery.
- Account area: private drafts, submitted/rejected/approved statuses, revision history, profile editing, and session-aware navigation.
- Moderation: React queue screens for reports, proposed catalog records, specs, fixes, and flags. The server decides eligibility for every action even when controls are hidden.
- Shared states: loading, empty, no evidence, backend unavailable, validation failure, permission failure, conflict, and success. Do not display sample data when real API requests fail.
- Filters and sorting live in URL parameters so results are shareable. Local component state handles temporary interaction; backend data remains authoritative. Add a client query/cache library only when concrete screens need shared caching or invalidation.
- Build a consistent design system: spacing, typography, contrast, cards/tables, labels, focus states, and reduced motion. Linux styling can remain, but pseudo-terminal decoration must not obscure hardware evidence or actions.

## 6. API contract and ownership

The browser frontend requires intentional authenticated writes. This supersedes the roadmap's temporary read-only API containment. Public anonymous access is read-only; authenticated access is restricted by object ownership and explicit actions, not unrestricted ModelViewSet CRUD.

Proposed application endpoints (to implement, not currently available):

| Operation | Contract and authorization |
|---|---|
| `GET /api/v1/machines/`, `/components/`, `/distros/` | Public approved catalog; bounded filters and pagination |
| `GET /api/v1/reports/{id}/` | Approved reports public; private revisions/drafts only owner or eligible reviewer |
| `GET /api/v1/me/` | Authenticated user's own private profile and capabilities; never shared-cache |
| `POST /api/v1/catalog-proposals/` | Contributor proposes an addition; server controls review state |
| `POST /api/v1/reports/` | Contributor creates a draft; author comes from session |
| `PATCH /api/v1/reports/{id}/` | Owner edits own draft; protected fields rejected |
| `POST /api/v1/reports/{id}/submit/` | Owner submits complete draft; transaction validates all observations |
| `POST /api/v1/reports/{id}/revisions/` | Owner proposes a change to published evidence; approved version remains visible |
| `POST /api/v1/reports/{id}/comments/` | Contributor comments on visible approved record |
| `PUT /api/v1/reports/{id}/vote/`, `DELETE .../vote/` | Set/remove current user's one vote; no self-vote or arbitrary author |
| `POST /api/v1/reports/{id}/flags/` | Authenticated flag, bounded choices and abuse limits |
| `POST /api/v1/moderation/reports/{id}/decision/` | Eligible reviewer approves/rejects a pending revision; actor and reason logged |

Fixes, spec proposals, evidence, and other moderation queues follow the same actor/revision rules and must be added to OpenAPI before frontend use. Authentication routes follow allauth's actual headless schema separately.

API conventions:

- Paginated lists have one consistent shape, for example `{count, next, previous, results}`. Initial default 20 and hard maximum 100; search candidate limits enforced server-side. Treat this as a deliberate API contract change where current endpoints differ.
- Separate public, private, input, and moderation serializers. Avoid `fields='__all__'` on public APIs. Server derives authors, reviewer identities, timestamps, status transitions, and compatibility summaries.
- Error shape: `{code, message, field_errors, request_id}`. Use 400 for invalid fields, 403 for denied session-auth requests, 404 for unavailable/private objects where appropriate, 409 for stale revision conflicts, and 429 for throttling. Account for DRF session authentication returning 403 for unauthenticated requests; the client must not assume every 403 means session expiry.
- Updates carry a revision number. Stale revisions return 409; duplicate moderation decisions cannot duplicate trust events. Unique constraints and transactional locking enforce the rule under concurrent requests.
- Generate types from OpenAPI and fail CI on unreviewed incompatible changes. TypeScript catches shape errors; it does not replace backend validation or permissions.
- Search, ranking, and compatibility arithmetic live only in backend selectors/services. Frontend displays the returned evidence counts and outcomes.

## 7. Session security and OAuth flow

Keep Django as the sole session authority. Use the headless browser flow supported by the selected allauth release; validate login, logout, account recovery, and GitHub callback behavior before migrating the account UI.

1. Frontend obtains session state and CSRF initialization through the configured backend auth integration.
2. Account login and other unsafe requests include the required CSRF token. Enforce CSRF on anonymous login too; DRF's ordinary session check alone is not sufficient for login views.
3. Django sets the session cookie with Secure and HttpOnly in production, a narrow host scope, and a SameSite setting compatible with the tested OAuth redirect flow. Keep all auth paths and callbacks under the public origin.
4. Browser mutations send cookies and CSRF headers. Backend checks authentication, object visibility, ownership/role, input fields, and valid state transitions independently.
5. Logout is a protected mutation and invalidates the session. Expired sessions preserve unsent form input while asking the user to sign in again.

Do not store session IDs, refresh tokens, or OAuth secrets in localStorage. No second Next.js authentication system or frontend-controlled role claim is introduced. GitHub secrets remain backend-only; reduce OAuth scopes to actual account-profile needs. Password recovery/email verification requires a functioning delivery path before email/password signup is exposed; until that is proven, retain existing accounts and pilot with GitHub sign-in rather than pretending console email delivers mail.

Same-origin routing avoids browser CORS requirements for the default deployment. If hosting forces different origins, explicitly redesign and test cookie domain/SameSite behavior, exact-origin CORS with credentials, CSRF trusted origins, and OAuth callbacks before launch. Never use wildcard credentialed CORS as a shortcut.

## 8. Data model and service boundary

Retain the prior roadmap's domain: stable Report records, model/variant identity, custom configurations, standalone components, test environment, feature observations, evidence, revisions, and moderation audit.

API handlers are thin: authorize request, validate input, invoke a service, serialize output. Services own transactional draft submission, proposal merge, review, and trust application. Selectors own public/private query boundaries and aggregation. Admin actions call the same services. Database constraints enforce uniqueness and legal combinations where possible.

An approved report and its approved observations contribute to summaries; drafts and pending revisions never do. Machine and component pages consume the same aggregation service. Older missing-context records remain readable with explicit limitations.

## 9. Caching and public/private data

Start public API-backed pages without persistent application caching; add it only after measuring. Anonymous catalog responses may later use a short documented TTL and revalidation after approval. All account, session, draft, and moderation responses must be private/no-store across browser, Next.js, and edge caches.

Public rendering uses anonymous API requests. Personalized controls obtain user state separately. If server rendering needs a private request, forward only the current request's necessary session context to the fixed backend, disable shared caching, and never log cookies. Prove with two-user tests that one user's rendered data cannot be served to another.

Mutation success invalidates affected client queries. Retry safe reads with bounds; do not blindly retry report creation or moderation writes. Disable duplicate submit controls for UX and enforce deduplication on the server for correctness.

## 10. Free operation and deployment

All selected application technologies can be used without paid APIs. This does not prove that an always-on Node frontend, Python backend, PostgreSQL, and persistent evidence storage can all be hosted indefinitely at zero cost by a particular provider.

The GitHub Student Developer Pack was checked during this design. It contains student offers, including time-limited hosting credits. Use eligible benefits for development/demo capacity only; require an export and expiry plan before relying on them. No hosting provider is selected or claimed to satisfy permanent free production in this document.

Provide a reproducible local deployment with two applications, a gateway, PostgreSQL, and persistent local evidence storage. For a public pilot, validate a concrete free-capacity combination against Node runtime support, Python service support, proxy behavior, cookie forwarding, sleep/cold starts, database/storage quotas, backups, and permitted use. This is a release gate. If free capacity cannot sustain the chosen design, reduce scope/capacity or choose a static frontend as an explicit architectural revision.

Avoid Kubernetes, message brokers, separate search clusters, and paid auth services initially. Introduce a worker/shared cache only for demonstrated needs, with its free hosting and failure behavior documented.

## 11. Migration stages and completion gates

| Stage | Frontend deliverable | Backend deliverable | Exit gate |
|---|---|---|---|
| 0: Baseline | Record current routes and important page states | Isolated database, backup, safe seeds | Reproducible local setup and restore |
| 1: Containment | Existing UI receives only urgent safety fixes | Repair existing privacy, permissions, moderation and accounting | Regression checks pass before opening new writes |
| 1B: Separate foundations | Next scaffold, shared UI, API client, frontend/backend folders, dev gateway | OpenAPI, explicit policies, session/headless integration | Browser renders one real API-backed public page and completes login/logout/CSRF-protected action |
| 2: Domain evolution | Generated types and fixture views reflect new identities | Additive identity/environment/observation migrations | Real historical records survive and independent frontend build succeeds |
| 3: Contribution slice | React catalog proposal, report wizard, account statuses, moderator queue | Narrow write endpoints and atomic revision workflow | User adds missing hardware, submits, revises, and moderator publishes entirely through React/API |
| 4: Discovery | React hardware pages, search/palette, filters, comparison, fixes | Shared summary/search/read contract | Counts agree, unknowns visible, and old URLs resolve correctly |
| 5: Cutover and quality | Replace remaining public/account/moderator templates, remove HTMX assets | Retire legacy partials/JSON routes after consumers migrate | End-to-end auth/data/SEO/accessibility/performance checks and rollback rehearsal pass |
| 6: Pilot | Observe real contributor and visitor journeys | Monitor errors, queues, quotas and restore capability | Sustainable free pilot with real evidence |

Migrate routes in small groups behind explicit gateway routing. Do not assign both frontend and backend ownership of the same product URL. Keep old public routes available until their replacement passes parity checks. Remove unused templates and partial endpoints only after no frontend references remain; preserve internal Django admin assets.

Deploy additive backend/schema changes first, then frontend consumers. Remove old API fields only after all clients stop using them. Rollback routes and frontend build without reversing additive data migrations; retain compatibility until the rollback window closes. Never combine physical repository relocation, schema backfill, and UI cutover into one unreviewable change.

## 12. Verification and engineering rules

- Separate frontend and backend dependency locks, environment examples, build commands, and CI jobs. Frontend public environment variables contain no secrets.
- Contract checks run when API changes. Browser regressions use a real disposable backend for auth/permissions; mocked API responses alone cannot prove integration.
- Cover anonymous/owner/other-contributor/maintainer/admin roles, malformed fields, stale revisions, repeated decisions, account deletion, missing hardware, and no-evidence cases.
- Test cookie and CSRF behavior through the gateway, including GitHub callback failure, session expiry, and login CSRF. Test private-cache isolation with two users.
- Verify direct deep links, pagination, URL filters, meaningful 404/503 states, public page HTML/metadata, keyboard forms, and narrow viewports.
- Correlate frontend/gateway/backend failures with request IDs; redact credentials and sensitive evidence. Health/readiness checks and backup restores belong in the operations runbook.
- Version new dependencies deliberately; recheck current docs at implementation time. The split does not fix current security defects automatically.

## 13. Primary sources consulted

These sources support framework behavior. The repository layout, API endpoints, and migration choices above are project-specific design decisions.

- [Next.js installation](https://nextjs.org/docs/app/getting-started/installation): App Router scaffold and environment requirements.
- [Next.js server/client components](https://nextjs.org/docs/app/getting-started/server-and-client-components): server-rendered pages with small interactive client boundaries.
- [Next.js backend-for-frontend guide](https://nextjs.org/docs/app/guides/backend-for-frontend): Next can expose endpoints, but they are public endpoints and are not a complete replacement for a backend; static export omits runtime-dependent behavior.
- [DRF authentication](https://www.django-rest-framework.org/api-guide/authentication/): session auth, CSRF requirements, and login-specific protection.
- [DRF permissions](https://www.django-rest-framework.org/api-guide/permissions/): authentication and object authorization are separate responsibilities.
- [django-allauth headless](https://docs.allauth.org/en/latest/headless/index.html): supported headless integration; confirm exact endpoints against selected version.
- [OpenAPI specification](https://spec.openapis.org/oas/latest.html): formal API descriptions; tooling compatibility determines chosen schema version.
- [OWASP HTML5 security guidance](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): avoid storing session identifiers in localStorage.
- [GitHub Student Developer Pack](https://education.github.com/pack/): current student offers; entitlement, duration, and quotas require verification for a concrete deployment.
