# Silicon Registry product and launch plan

## Product decision

Silicon Registry helps someone decide whether to buy hardware for Linux, install Linux on hardware they own, or fix a feature that stopped working. The product promise is a useful answer for the exact hardware and Linux environment, with enough evidence for the reader to judge the answer.

The current app has a catalog, sources, configuration-aware scores, private drafts, group discussions and moderation. The weak point is the path from a real machine to a trustworthy result. Seventeen sourced identities make the catalog searchable. They provide no hands-on evidence by themselves, and the received external observations still need source review.

Start the pilot with two slices: exact laptop variants and standalone Wi-Fi adapters. Laptops exercise configuration differences and common problems such as suspend, audio and external displays. Wi-Fi adapters exercise reliable ID matching and the workaround flow. Expanding the catalog before these journeys work creates more empty pages and harder moderation.

## Three end-to-end journeys

| User | First useful answer | What happens next |
| --- | --- | --- |
| Buyer compares a laptop | Search a SKU or model across both hardware types. Show exact matches, a variant picker for ambiguous results, and a clear distinction between no evidence, not tested and fails. | List the observed results for the selected distribution and kernel. Show test dates, different configurations, and a side-by-side comparison. Let the buyer save the model or request a test. |
| Owner fixes a Wi-Fi problem | Accept the adapter name or PCI/USB ID. Show the driver, tested kernels, feature outcomes, and known regressions or fixes for that exact configuration. | Link a verified workaround with its verification context. Offer a focused support group only when a problem still needs investigation. |
| Contributor adds evidence | Start from a hardware page. Suggest model and component matches. Ask for distribution, running kernel and test date. Offer a short hardware-specific checklist. | Preview precisely what will be public, save a draft, then submit. Show review status and corrections against the same report URL. |

The homepage should surface search and choosing a variant. It can show real evidence coverage once data exists. Keep user reputation, groups and the leaderboard accessible without requiring them to answer a hardware question. Use rank to recognize helpful work, not to weight compatibility outcomes automatically.

## Data intake and publication

| Source | Import policy | Public meaning |
| --- | --- | --- |
| Manufacturer product sheets and distributor documentation | Review exact model/SKU, hardware identifiers and regional differences. Store the source link on the identity. | Catalog facts only. |
| Distribution release pages | Record a normalized distribution, release and source. Treat support and certification claims as separate fields if used. | Context for observations. |
| Firsthand community reports | Collect the exact machine, OS, kernel, test date, observed feature and result. One reviewed revision can include multiple features. | Community test with review history and date. |
| External test or bug tracker | Store the source, relevant comment or section, disclosed environment, exact date if known and paraphrase. Deduplicate retellings of the same run. Review individually before publication. | Attributed external observation, with unknowns shown. |
| Local probe export | Later, offer a short inventory command/export based on a stable local format. Show matching suggestions and an editable privacy preview. Remove serials, hostnames and account names before upload. | Matched hardware facts. The user still records and confirms test outcomes. |

Keep GLM as a research assistant. Its output passes through draft intake and claim review. The field that matters is each cited claim, so one source page can support a model name while other details remain unresolved. For a regression timeline, compare the same hardware and feature across kernel versions. A difference across two reports is a lead until someone confirms comparable configurations. Display sample size and freshness with any score.

Pilot collection can start with machines contributors already own. Give them a 5-minute checklist for boot/install, Wi-Fi, audio, suspend/resume and external display. Mark features untested when the contributor skips them. Ask reviewers to close the loop by requesting missing identities or linking a verified workaround. The backlog should show which models people tried to find and which tests are missing, using aggregate statistics with no uploaded diagnostic content.

## Rollout and acceptance

1. **Private pilot on the deployed stack.** Configure one host and hostname, back up the real records and media, rehearse restore, provision test accounts, and confirm login, uploads, approval, retraction and image/static delivery through HTTPS. Use a shared write quota before opening signup. Log request IDs, errors and moderation age without report bodies or credentials.
2. **Seed the pilot catalog.** Keep the current imported identity references. Build a review inbox for external evidence. Demonstrate that an unmatched SKU and an incomplete bug report stay quarantined, and that an accepted report can be traced to its actual test. Measure how many popular searches land on a specific variant with at least one usable observation.
3. **Polish the decision and contribution flows.** Search across hardware types by default, rank exact SKU/PCI/USB IDs, offer alias matches and avoid silently selecting an ambiguous result. Run buyer, owner and contributor journeys at desktop and mobile sizes. Require keyboard access and an accessible compare result. Record search success, abandoned drafts and moderator turnaround before expanding categories.
4. **Introduce follow-through.** Publish verified workarounds, add observed kernel comparisons, and surface relevant groups and saved hardware updates. Publish supported scope and unresolved coverage. Expand only after the pilot demonstrates that readers get reliable answers and contributors can reproduce them.

Use the existing Next.js, Django, PostgreSQL and Caddy stack. The strongest argument against starting narrowly is slower catalog growth. In exchange, failures in identity, evidence and review are easier to discover and fix before they propagate to thousands of empty or misleading pages.

## Future roadmap

### After the pilot — distribution spaces

Organize community spaces around distributions. Use families as an optional browsing shortcut, with direct search for familiar names such as Ubuntu. Keep devices and components as searchable tags and filters so a single discussion can cover several models without creating a group for every part. Preserve global hardware search for people still choosing a distribution.

For example, a visitor can browse the Debian family, open Ubuntu and filter discussions by AX210. A visitor starting on the AX210 page can see the same Ubuntu discussion. Family membership helps discovery only. Keep each compatibility score tied to the distribution and release actually tested.

Give each Linux distribution a home with its own search. A visitor opens **Distributions → Ubuntu**, searches for “AX210 Wi-Fi” within Ubuntu, and sees matching hardware, reports, fixes and discussions. Offer the same flow for Arch Linux, Fedora, Linux Mint and other cataloged distributions.

- Start with all releases in the selected distribution. Let visitors narrow by release or kernel. Keep related distributions such as Ubuntu and Linux Mint distinct.
- Keep the distribution visible in the search box and preserve it in shareable URLs, filters, comparisons and back navigation. Offer an explicit **Search all distributions** action.
- Verify that a Fedora-only observation never contributes to an Ubuntu result. If Ubuntu has no evidence, say so and offer a way to contribute a test.

### Long-term research — optional premium diagnostics

Explore a service where owners provide their device model, components, Linux distribution, release, kernel and symptoms. With consent, an AI assistant could compare the setup with published evidence, reproduce the issue in an isolated environment, try a proposed fix and repeat the original test.

Show what ran, where it ran, the before-and-after results, unresolved questions and rollback steps. Label AI predictions, sandbox observations and physical hardware tests separately. A virtual machine alone cannot confirm that a particular laptop's fingerprint reader, Wi-Fi radio or suspend behavior works. Require a matching physical device or an owner-run check for those claims.

Before offering paid access, evaluate reproducibility on known cases, privacy and deletion controls for diagnostics, the cost of physical testing, and explicit owner approval for any changes to their machine. Keep the community catalog and distribution search free.

## Deployment choices

The previous Render blueprint runs the legacy Django service alone. Render's free PostgreSQL expires and its free web instances have an ephemeral filesystem. The public profile instead deploys all four services on one Linux host with HTTPS and persistent volumes. [Render free restrictions](https://render.com/docs/free)

An existing Linux machine is a no-subscription path if it has stable connectivity, reachable ports and separate backups. Use a student benefit only after verifying allowance, renewal and overage rules with the actual account. The GitHub Student Developer Pack lists time-limited benefits including some domains. Free hosting and public data retention depend on the host. [Student Developer Pack](https://education.github.com/pack)

[Deployment commands and recovery](operations/deploy-and-recover.md)
