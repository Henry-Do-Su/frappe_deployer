# Production environment

`production/production.yml` runs one bench with one site on a single server:
Frappe/ERPNext, MariaDB and Redis behind Traefik, with HTTPS certificates from
Let's Encrypt.

Developed on Ubuntu. Other Linux distributions with a current Docker Engine
should work the same way.

## Contents

1. [Prerequisites](#prerequisites)
2. [Deploying](#deploying)
3. [Day-to-day commands](#day-to-day-commands)
4. [Updating](#updating)
5. [Backups](#backups)
6. [Upgrading from an older copy of this repository](#upgrading-from-an-older-copy-of-this-repository)
7. [What is exposed](#what-is-exposed)

## Prerequisites

- A DNS record for your domain pointing at the server's public IP address.
- Ports 80 and 443 open to the internet. Port 80 is needed for the Let's
  Encrypt challenge and redirects to HTTPS.
- Docker Engine with the Compose plugin (`docker compose`, not the retired
  `docker-compose`). See the
  [Docker documentation](https://docs.docker.com/engine/install/).

## Deploying

1. Clone the repository on the server:

   ```bash
   git clone https://github.com/Henry-Do-Su/frappe_deployer.git
   cd frappe_deployer/production
   ```

2. Create your configuration from the example. `.env` is git-ignored so your
   passwords are never committed:

   ```bash
   cp .env.example .env
   chmod 600 .env
   ```

3. Edit `.env`:

   | Variable | Meaning |
   | --- | --- |
   | `IMAGE`, `IMAGE_TAG` | Image to run. The official `frappe/erpnext`, or [your own](image_build.md). Pin an exact tag. |
   | `INSTALL_APPS` | Apps installed when the site is created, comma separated. They must be in the image. |
   | `SITE_NAME` | Your domain, for example `erp.example.com`. |
   | `ADMIN_PASS` | Password for the `Administrator` user. |
   | `LE_EMAIL` | Email address for Let's Encrypt. |
   | `DB_ROOT_PASS` | MariaDB root password. |

   Put values containing `$`, `#` or spaces in single quotes.

4. Start the stack and follow the site creation, which takes a few minutes:

   ```bash
   docker compose -p production -f production.yml up -d
   docker compose -p production -f production.yml logs -f create-site
   ```

5. Open `https://<SITE_NAME>` and log in as `Administrator`.

`create-site` only creates the site when it does not exist yet. Changing
`ADMIN_PASS` or `INSTALL_APPS` later has no effect on an existing site; use
`bench` for that (see below).

## Day-to-day commands

The examples below use this alias:

```bash
alias dc='docker compose -p production -f production.yml'
```

```bash
dc ps                                   # status
dc logs -f backend                      # follow a service's logs
dc exec backend bench --site all list-apps
dc exec backend bench --site <SITE_NAME> install-app <app>
dc exec backend bench --site <SITE_NAME> set-admin-password '<new password>'
dc down                                 # stop (data is kept in volumes)
```

## Updating

Frappe and ERPNext publish security fixes in point releases, so update
regularly.

1. Take a backup (see below).
2. Set the new `IMAGE_TAG` in `.env`.
3. Pull, restart and migrate:

   ```bash
   dc pull
   dc up -d
   dc exec backend bench --site all migrate
   ```

Read the release notes before moving to a new major version (for example v15
to v16).

## Backups

The `backup` service runs `bench --site all backup --with-files` every
`BACKUP_INTERVAL` (default `6h`). Backups are written inside the `sites`
volume, under `<SITE_NAME>/private/backups`.

They are on the same server as the data they protect. Copy them elsewhere on a
schedule, for example:

```bash
docker cp "$(dc ps -q backend)":/home/frappe/frappe-bench/sites/<SITE_NAME>/private/backups ./backups
```

Run a backup on demand with:

```bash
dc exec backend bench --site all backup --with-files
```

The official image also ships [restic](https://restic.net/) if you prefer encrypted
off-site snapshots. Test a restore before you rely on any backup.

## Upgrading from an older copy of this repository

Earlier versions of `production.yml` pinned ERPNext v15.9.1, Traefik 2.5 and
MariaDB 10.6. If you deployed with one of those:

1. **Back up first**, including the database volume. The MariaDB upgrade
   below cannot be undone.
2. Keep your existing `.env` (it is no longer tracked by git, so pulling will
   not overwrite it) and add the new required variable `IMAGE_TAG`, plus
   `IMAGE` and `INSTALL_APPS` if you do not use the defaults. The `DB_HOST`,
   `DB_PORT`, `DB_USER`, `REDIS_*` and `SOCKETIO_PORT` variables are no longer
   used and can be removed.
3. Apply the new file and migrate:

   ```bash
   docker compose -p production -f production.yml up -d --remove-orphans
   docker compose -p production -f production.yml exec backend bench --site all migrate
   ```

What changes:

- MariaDB moves from 10.6 to 11.8 and upgrades its data files automatically on
  first start.
- Traefik moves from 2.5 to 3.x. Your existing certificates are reused.
- Port 8080 is no longer published. If something reached the site through it,
  use HTTPS on 443 instead.
- The `redis-cache-data` volume is no longer used and can be deleted.
- If you built a custom image with the old `production/Containerfile`,
  [rebuild it](image_build.md) from the upstream recipe.

## What is exposed

- Only Traefik publishes ports: 80 (redirects to HTTPS) and 443.
- MariaDB, Redis and the Frappe services are on an internal network that
  Traefik is not attached to.
- Traefik reads the Docker socket read-only to discover the frontend
  container. Anything that can read the Docker socket can still see container
  details, so keep the server itself locked down.
- Container logs are capped at 5 files of 10 MB per service.

