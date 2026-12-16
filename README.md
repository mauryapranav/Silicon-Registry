# Silicon Registry | Linux hardware compatibility

Will Wi-Fi, suspend and battery reporting work on a particular laptop? Silicon Registry lets you compare hardware reports by Linux distribution and inspect the evidence behind each result.

**Try the comparison.** Select Ubuntu 24.04, open the Firline battery reports, then switch to Fedora 43. The demo keeps conflicting observations visible and distinguishes missing evidence from a failed test.

[![Side-by-side hardware comparison with battery evidence](docs/screenshots/comparison.png)](docs/screenshots/comparison.png)

The [React and Next.js interface](frontend/) reads from a [Django REST API](backend/). PostgreSQL stores hardware records, reported configurations and review decisions. Moderators review submissions before publication.

## Try the populated demo

From the repository root with Docker Compose installed, run these commands once to create and seed the demo database.

```powershell
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml up --wait -d db
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml build backend frontend
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml run --rm backend python manage.py migrate --noinput
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml run --rm backend python manage.py seed_showcase
docker compose -f infra/compose.yaml -f infra/compose.demo.yaml up --wait -d
```

Open the [demo catalog](http://127.0.0.1:8081/) or go straight to the [Ubuntu comparison](http://127.0.0.1:8081/compare?showcase=1&distribution=Ubuntu+24.04). On subsequent runs, use the final command to start the existing demo. This stack binds to localhost and has its own database. It contains three fictional laptops and seven synthetic reports for Ubuntu 24.04 and Fedora 43.

Open **Evidence** on the Firline battery result to see two reports that disagree. Switch to Fedora 43 to see how the selected release changes the results and report counts. The tables distinguish a failed test, a feature marked untested, absent hardware, and a result with no evidence.

Press **Ctrl K** or **Command K** anywhere to search the catalog. The desktop layout adapts the [original Hyprland-inspired draft](https://github.com/mauryapranav/hyperland-style-showcase).

![Hardware catalog with terminal search and distribution counts](docs/screenshots/catalog.png)

![Ubuntu compatibility comparison with highlighted differences and expanded battery evidence](docs/screenshots/comparison.png)

![Firline Fieldbook 14 Linux compatibility card](docs/screenshots/compatibility.png)

## Run locally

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
