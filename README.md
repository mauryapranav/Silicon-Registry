# Silicon Registry

**Will Wi-Fi still work after suspend?** A laptop can boot Linux perfectly and still leave you reconnecting to the network every time you open the lid.

Silicon Registry lets you compare Linux hardware reports by device and distribution. Check the features you rely on, see which configuration someone tested, and read both accounts when people disagree.

> **Branch guide** · This page previews the Django and React rebuild on [codex/layered-rebuild](https://github.com/mauryapranav/Silicon-Registry/tree/codex/layered-rebuild). The default branch contains the earlier Django and HTMX application. Switch branches before running the demo.

[Run the local demo](https://github.com/mauryapranav/Silicon-Registry/tree/codex/layered-rebuild#try-the-populated-demo) · [What to test](#what-to-test) · [Project roadmap](https://github.com/mauryapranav/Silicon-Registry/blob/codex/layered-rebuild/docs/product-launch.md)

[![Ubuntu laptop comparison with conflicting battery reports expanded](https://github.com/mauryapranav/Silicon-Registry/raw/codex/layered-rebuild/docs/screenshots/comparison.png)](https://github.com/mauryapranav/Silicon-Registry/blob/codex/layered-rebuild/docs/screenshots/comparison.png)

## Read a comparison in 30 seconds

1. Choose **Ubuntu 24.04** and find the Firline Fieldbook 14.
2. Open **Evidence** on the battery result. Two reports disagree. Inspect each configuration before deciding which applies to you.
3. Switch to **Fedora 43**. Notice how the report count changes. A blank result means there is no evidence for that selection. A failure means somebody tested the feature and saw it fail.

The local demo uses **three fictional laptops and seven synthetic reports**. Use it to explore the interface. It cannot tell you which laptop to buy.

## What to test

The most useful first contribution is a repeatable test on hardware you own. Start with one laptop variant or one Wi-Fi adapter. A second test of a disputed result is especially valuable.

| Include | Example report (illustrative) |
| --- | --- |
| Device | Exact laptop model and Wi-Fi chipset |
| Environment | Distribution, release, running kernel, driver and test date |
| Steps | Connect to Wi-Fi, close the lid, wait one minute, then resume |
| Observation | Wi-Fi reconnected on two of three attempts |
| Workaround | Toggling Wi-Fi restored the connection on the third attempt |

Use the [issue tracker](https://github.com/mauryapranav/Silicon-Registry/issues) to share a short test case or flag a discrepancy. Search for the model first. Omit serial numbers, MAC addresses, network names, usernames and raw system logs. An issue is a lead for review, not a published compatibility result.

## Next up: did a kernel update break it?

The proposed pilot starts with **laptops and Wi-Fi adapters**. Repeat the same test on the same hardware before and after a kernel change. Record both outcomes and any other changes. A difference is a reason to investigate, not proof of the cause.

- **Find a test to run.** List missing tests and conflicting reports by hardware variant.
- **Check a fix.** Ask a second owner to reproduce a workaround and record the versions where it helped.
- **Show coverage.** Count reviewed hands-on reports separately from catalog entries and demo data.

These are planned improvements. The current rebuild already supports side-by-side comparisons, report review and configuration-specific results.

## Try the populated demo

From a fresh clone of this repository with Docker Compose installed, run these commands once to create and seed the demo database.

```powershell
git switch codex/layered-rebuild
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml up --wait -d db
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml build backend frontend
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml run --rm backend python manage.py migrate --noinput
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml run --rm backend python manage.py seed_showcase
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml up --wait -d
```

Open the [demo catalog](http://127.0.0.1:8081/) or go straight to the [Ubuntu comparison](http://127.0.0.1:8081/compare?showcase=1&distribution=Ubuntu+24.04). On subsequent runs, use the final command to start the existing demo. This stack binds to localhost and has its own database.

[Development setup and tests](https://github.com/mauryapranav/Silicon-Registry/tree/codex/layered-rebuild#verify) · [Deployment and recovery](https://github.com/mauryapranav/Silicon-Registry/blob/codex/layered-rebuild/docs/operations/deploy-and-recover.md)

## Licensing

This repository has no declared project license yet. Code and hardware data licensing remain open decisions.

<details><summary>Earlier Django and HTMX application on main · technical reference</summary>

### Features

| Feature | Description |
|---------|-------------|
| **Compatibility Reports** | Tiered boot status — Gold, Silver, Bronze, Broken |
| **Machine Registry** | Growing database of laptops, desktops, mini PCs |
| **Hardware Specs** | CPU, GPU, RAM, storage, display, battery per device |
| **Component Tracking** | Per-component status: Wi-Fi, Audio, GPU, Bluetooth |
| **Driver Fix Library** | Community workarounds, kernel params, driver guides |
| **Trust System** | Reputation-based moderation with audit-trailed scoring |
| **Spec Suggestions** | Crowdsourced spec updates with proof-based verification |
| **Fuzzy Search** | Typo-tolerant search with "did you mean" suggestions |
| **HTMX UI** | Fast, partial-reload interface without a JS framework |
| **REST API** | Read-only JSON API for machines, reports, components, distros |

---

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, Django 5, Django REST Framework |
| Frontend | HTML5, Tailwind CSS (CDN), HTMX, Lucide Icons |
| Database | MySQL (utf8mb4) |
| Auth | django-allauth (GitHub OAuth) |
| Deployment | Render |

---

### Architecture

### Data Model
- **Single unified `Report` model** with nullable FKs across machines, components, and distros — keeps votes/comments centralized and reduces join complexity.
- **`TrustEvent` audit log** — every trust score change is explicitly recorded; penalties require moderator approval before affecting a user's score.
- **Generic interactions** — voting and flagging use Django's `ContentTypes` framework, making them work across any future entity.

### Pages & Routing
```
/                     → Homepage — hero, stats, top hardware
/machines/            → Browse all machines with filters
/machines/<slug>/     → Machine detail — specs, component matrix, reports
/components/<slug>/   → Component detail — driver info, compatibility arc
/reports/<id>/        → Report detail — component results, comments, votes
/search/              → Fuzzy search across machines, components, reports
/leaderboard/         → Contributors ranked by trust score
/profile/<username>/  → User profile — stats, reports, fixes
/mod/                 → Moderator dashboard — pending queue management
/api/                 → REST API (read-only)
```

</details>
