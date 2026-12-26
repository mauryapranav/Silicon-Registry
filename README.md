# Silicon Registry

**Will Wi-Fi still work after suspend?** A laptop can boot Linux perfectly and still leave you reconnecting to the network every time you open the lid.

Silicon Registry lets you compare Linux hardware reports by device and distribution. Check the features you rely on, see which configuration someone tested, and read both accounts when people disagree.

[Try the demo](#try-the-populated-demo) · [What to test](#what-to-test) · [Project roadmap](docs/product-launch.md)

[![Ubuntu laptop comparison with conflicting battery reports expanded](docs/screenshots/comparison.png)](docs/screenshots/comparison.png)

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

From the repository root with Docker Compose installed, run these commands once to create and seed the demo database.

```powershell
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml up --wait -d db
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml build backend frontend
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml run --rm backend python manage.py migrate --noinput
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml run --rm backend python manage.py seed_showcase
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml up --wait -d
```

Open the [demo catalog](http://127.0.0.1:8081/) or go straight to the [Ubuntu comparison](http://127.0.0.1:8081/compare?showcase=1&distribution=Ubuntu+24.04). On subsequent runs, use the final command to start the existing demo. This stack binds to localhost and has its own database.

Press **Ctrl K** or **Command K** anywhere to search the catalog. The desktop layout adapts the [original Hyprland-inspired draft](https://github.com/mauryapranav/hyperland-style-showcase).

<details><summary>See the catalog and device card</summary>

![Hardware catalog with terminal search and distribution counts](docs/screenshots/catalog.png)


![Firline Fieldbook 14 Linux compatibility card](docs/screenshots/compatibility.png)

</details>

## Run locally with an empty catalog

With Docker Compose available, from the repository root:

```powershell
docker compose -f infra/compose.yaml up --wait -d db
docker compose -f infra/compose.yaml build backend frontend
docker compose -f infra/compose.yaml run --rm backend python manage.py migrate --noinput
docker compose -f infra/compose.yaml up --build -d
```

Open `http://127.0.0.1:8080`. An empty catalog contains no sample compatibility claims. Create a local administrator and add catalog entries through Django admin:

```powershell
docker compose -f infra/compose.yaml exec backend python manage.py createsuperuser
```

Use `http://127.0.0.1:8080/admin/` for catalog data. To make an account a reviewer in the public workspace, set its registry role to Maintainer or Admin. A different contributor account is required for a reviewable test. Public accounts sign in through allauth's browser API.

For native development, use Python 3.12, Node 24, and a local PostgreSQL database. Copy the example settings and configure the local database. Set `CSRF_TRUSTED_ORIGINS=http://127.0.0.1:3000` for local frontend requests. Run migrations against the local database before starting either application.

```powershell
python -m venv venv
./venv/Scripts/python.exe -m pip install -r backend/requirements.txt
./venv/Scripts/python.exe backend/manage.py migrate
./venv/Scripts/python.exe backend/manage.py runserver 127.0.0.1:8000
```

In another terminal:

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

## Verify

```powershell
./venv/Scripts/python.exe backend/manage.py test registry.tests --settings=silicon_registry.test_settings --noinput
npm --prefix frontend test
npm --prefix frontend run build
python -m unittest discover -s infra/tests
```

The backend test profile uses temporary SQLite. CI also includes a disposable PostgreSQL service. The Windows browser smoke script uses Chrome, free ports 3000 and 8000, a built frontend and an isolated temporary database.

```powershell
./infra/browser-smoke.ps1
```

The [operations guide](docs/operations/deploy-and-recover.md) covers local setup, the separate public HTTPS profile, backups and recovery. See the [product and launch plan](docs/product-launch.md) for rollout and evidence quality gates. See the [rebuild ledger](docs/operations/rebuild-progress.md) for completed work and remaining release checks.

## Community features and seed data

Compatibility scores use published observations. The score combines 100 for works, 75 for a workaround, 50 for issues and 0 for fails, divided by the number of tested observations. Untested and absent features remain visible in coverage but are excluded from the score. Reports with no tested outcomes remain unscored. Hardware summaries keep different tested variants, host configurations and Linux environments separate.

Contributor profiles and rankings show net reputation from approved rewards and penalties. A revised or retracted report keeps its historical reputation event. Groups are public discussions after moderator approval. Contributors propose a group against a component and Linux release from the catalog, then join an approved thread to post. Resolved threads are read-only.

[Copy the GLM data collection prompt](docs/data-seeding-prompt.md). Its output is a sourced research file for human review before seeding.

## Licensing

This repository has no declared project license yet. Code and hardware data licensing remain open decisions.
