# Deploy and recover

## Local topology

Compose runs PostgreSQL, Django, Next.js and Caddy. Only the gateway and a loopback database port are published. Django handles approved evidence downloads and rejects unauthorized private evidence requests. Caddy denies direct access to media files. Use separate credentials and a production HTTPS gateway before publishing the service.

## Migrate an existing installation

1. Inventory rows, assets and legacy URLs on a read-only copy. Verify the actual database engine and version.
2. Run `python backend/manage.py backfill_legacy_publications` for a read-only count and missing-kernel inventory.
3. Pause writers. Export PostgreSQL and media together, and verify the resulting manifest. Store a copy separately from the application host.
4. Rehearse the migration and restore on a disposable database. Run `python backend/manage.py backfill_legacy_publications --apply` on the restored copy. Compare report IDs and counts, open representative approvals, and verify private drafts and downloads cannot be read by another account.
5. Apply database migrations explicitly, collect static assets, then start the built applications. A readiness response confirms database connectivity. Test authentication, publication and retraction through the public URL before reopening writes.
6. If a release must be rolled back after accepting new writes, use a compatible release or pause writes while reconciling them. Preserve post-snapshot contributions before a restore.

## Verify a backup

Install the PostgreSQL client tools matching the database major version. Configure libpq connection details with an appropriate password file or environment variables. The backup script does not read the application settings.

```text
python infra/backup_restore.py backup --help
python infra/backup_restore.py verify --help
python infra/backup_restore.py restore --help
```

The script creates a new directory with a database archive, media, and a SHA-256 manifest. The restore command accepts a new database named `sr_restore_*` on a loopback server and a fresh media destination. Run it on a disposable database server, then open representative reports and compare inventory. Record elapsed restore time on the actual deployment hardware. Retain backups independently and periodically rerun the drill.

The software stack requires no paid subscription. Public hosting capacity, persistent storage and backup retention must be verified against the chosen host before launch.

## Public HTTPS profile

Use this profile on a Linux host with Docker Compose support for override tags. Allocate durable storage and backups, give the host a DNS name, and forward ports 80 and 443 to Caddy. [Compose production overrides](https://docs.docker.com/compose/how-tos/production/) and [Caddy HTTPS prerequisites](https://caddyserver.com/docs/automatic-https/).

Copy `.env.production.example` to the ignored `.env.production`. Set a bare DNS hostname and generate two separate random secrets. The database password is embedded in a connection URL. Generate a random hex password so it can be used without URL escaping. Restrict access to this file. Run the following from the repository root on the chosen host:

```text
docker compose --env-file .env.production -f infra/compose.yaml -f infra/compose.production.yaml config --quiet
docker compose --env-file .env.production -f infra/compose.yaml -f infra/compose.production.yaml up --wait -d db
docker compose --env-file .env.production -f infra/compose.yaml -f infra/compose.production.yaml build backend frontend
docker compose --env-file .env.production -f infra/compose.yaml -f infra/compose.production.yaml run --rm --no-deps backend python manage.py migrate --noinput
docker compose --env-file .env.production -f infra/compose.yaml -f infra/compose.production.yaml up --wait -d --no-build
```

The production project has separate named volumes for PostgreSQL, media and Caddy certificates. The database has no host port. Backend and frontend are reachable via Caddy on one origin. Caddy issues HTTPS certificates for the configured public DNS name. Public registration is disabled for the pilot. Use Django admin to provision pilot accounts. Existing accounts can sign in.

Before opening the pilot, verify health, password login, a full test contribution, moderation, rollback and recovery on the selected host. Validate OAuth callbacks and email delivery before advertising those flows. Choose a durable backup destination and test restoring both the database and media. Treat the existing Render configuration as a legacy backend preview.

See the [product and launch plan](../product-launch.md).
