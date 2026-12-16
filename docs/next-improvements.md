# Next improvements for Silicon Registry

The main risks are publishing unreliable evidence, opening writes without abuse controls, and losing submissions during a deployment or restore. The strongest existing foundations are revision-based review, tested PostgreSQL concurrency, explicit Linux test context, and a working browser journey. Extend those foundations.

| Order | Non-functional improvement | Acceptance check |
| --- | --- | --- |
| 1 | Add shared write quotas and abuse handling for uploads, comments, group posts and catalog proposals. Bound public list responses. | A burst across two Django workers produces consistent limits and a useful 429 response. A blocked request creates no records. The application currently uses process-local caching and sets no global DRF throttling. |
| 2 | Test recovery with a representative database and evidence files. Add backup age and disk alerts. | Restore into an isolated instance, reconcile counts and checksums, and confirm attachment permissions. Record measured recovery time. The existing 2.25-second drill covers synthetic database rows. |
| 3 | Add request IDs, route latency, error counts and queue age. Keep telemetry free of tokens, private evidence and raw report bodies. | Trace an intentional local 500 across Caddy and Django using an ID. Detect an aging review backlog and a stale backup. |
| 4 | Add Chrome end-to-end checks to CI. Extend keyboard, screen-reader and zoom coverage for reports, comparisons and moderation. | Test draft through retraction on every relevant PR. Check WCAG 2.2 AA manually as well as with axe on the core routes. |
| 5 | Build a search relevance and latency baseline. Check six real query types including exact SKU, chipset ID, punctuation, aliases, typos and ambiguous models. | Use a reviewed query set with expected matches. Keep the existing 500 ms p95 benchmark target and measure again after seed import. Add PostgreSQL trigram indexes only when measured query plans justify them. |
| 6 | Reduce evidence storage cost as volume grows. Show upload and retention limits before submission. | Monitor database size and restore time by evidence volume. Move bytes out of PostgreSQL only if growth threatens restore or hosting limits. Preserve draft/revision authorization and test orphan cleanup. |

| Order | Product feature | First useful version |
| --- | --- | --- |
| 1 | Evidence review for imports | Show a preview with source URLs, matched catalog IDs, duplicates and missing facts. Review sourced external tests under their original provenance. Label source type and test date on public pages. |
| 2 | Hardware identity and search | Search PCI/USB IDs, manufacturer aliases and exact SKUs. When a model ships with different chips, show the choices before showing a score. |
| 3 | Kernel regression timeline | Compare the same variant, feature and distribution across observed kernels. Mark apparent regressions and fixes as observations, and show disagreement and sample size. |
| 4 | Guided test checklist and probe preview | Give users a short checklist for the hardware category. Later accept selected local diagnostic exports after a preview that removes serial numbers, hostnames and usernames. Require explicit user outcomes. |
| 5 | Verified workaround library | Link a workaround to the exact hardware, feature and Linux context. Show the source, last observed success, known limits and a way to report that it stopped working. Reuse accepted legacy driver fixes where their context is available. |
| 6 | Saved hardware and in-app alerts | Follow a component or configuration. Notify on a newly reviewed report, confirmed workaround or group reply. Add email only after deliverability is verified. |

Build the first three reliability items and the evidence review screen while waiting for research JSON. Once the reviewed intake arrives, use it to build the search benchmark and prioritize real variants. Retain the current Next.js, Django and PostgreSQL stack. The main cost of this order is putting some visible features later, but better evidence and recovery make each later feature more useful. Defer a universal hardware rank, AI-generated outcomes, live chat, a separate search service and a cache migration until there is evidence of demand or a measured bottleneck.

References: [WCAG 2.2 AA criteria](https://www.w3.org/TR/WCAG22/) and [PostgreSQL 17 trigram indexes](https://www.postgresql.org/docs/17/pgtrgm.html). Status and measurement baseline: [rebuild progress](operations/rebuild-progress.md).
