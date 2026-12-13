# Development environment

A dev container with Frappe, MariaDB and Redis. Opening the repository in the
container creates a bench, a site and the apps you list, then starts the dev
server.

Developed and tested on Linux. On Windows, clone the repository inside the
WSL2 filesystem (not under `/mnt/c`), otherwise the bench will be very slow.

## Contents

1. [Quick start (VS Code)](#quick-start-vs-code)
2. [JetBrains IDEs](#jetbrains-ides)
3. [What gets created](#what-gets-created)
4. [Choosing the Frappe version](#choosing-the-frappe-version)
5. [Adding apps](#adding-apps)
6. [Private repositories](#private-repositories)
7. [Installer options](#installer-options)
8. [Starting again from scratch](#starting-again-from-scratch)
9. [Defaults](#defaults)

## Quick start (VS Code)

1. Install Docker and the
   [Dev Containers extension](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)
   (`ms-vscode-remote.remote-containers`).
2. Clone the repository and open it:

   ```bash
   git clone https://github.com/Henry-Do-Su/frappe_deployer
   code frappe_deployer
   ```

3. Optional: edit `development/apps.json` to choose the apps to install
   (see [Adding apps](#adding-apps)).
4. Run **Dev Containers: Reopen in Container** from the command palette.

The first start takes several minutes: it runs `development/installer.py`,
which downloads Frappe and builds its assets. Progress is shown in the
terminal. When it finishes, a `server` terminal runs `bench start`.

5. Open <http://localhost:8000> and log in as `Administrator` / `admin`.

If the installer fails, fix the cause and run it again from a terminal in the
container. Steps that already succeeded are skipped:

```bash
python development/installer.py
```

## JetBrains IDEs

These steps use PyCharm Professional. Other JetBrains IDEs with dev container
support work the same way.

1. Clone the repository and open it in the IDE.
2. Open `.devcontainer/devcontainer.json` and click the dev container icon in
   the gutter:

   ![img.png](img.png)

3. Choose **Create Dev Container and Mount Sources**:

   ![img_1.png](img_1.png)

4. When the installer has finished, set the project interpreter to
   `/workspace/frappe-bench/env/bin/python`.

To start the container from JetBrains Gateway instead, follow
<https://www.jetbrains.com/help/idea/connect-to-devcontainer.html#start_from_gateway>.

## What gets created

| Item | Location |
| --- | --- |
| Bench | `frappe-bench/` in the repository root (git-ignored) |
| Site | `development.localhost` |
| Apps | Frappe plus everything in `development/apps.json` |
| Database | MariaDB in the `mariadb` container, data in a Docker volume |

Inside the container the repository is mounted at `/workspace`, so the bench
is at `/workspace/frappe-bench`. Run `bench` commands from there.

To create your own app:

```bash
cd /workspace/frappe-bench
bench new-app my_app
bench --site development.localhost install-app my_app
```

## Choosing the Frappe version

The default is `version-15`. To use another branch, create
`.devcontainer/.env` **before** the first start:

```dotenv
FRAPPE_BRANCH=version-16
```

Use matching branches for the apps in `development/apps.json`.

The container image is `frappe/bench:latest`, which currently ships Python
3.14 and 3.12 and Node 24 and 22. Two more settings are available:

- Pin the image for a reproducible environment by adding
  `BENCH_IMAGE=frappe/bench:<tag>` to `.devcontainer/.env`
  ([available tags](https://hub.docker.com/r/frappe/bench/tags)).
- Build the bench with the older Python by adding `-p 3.12` to the
  `postCreateCommand` in `.devcontainer/devcontainer.json`. This only applies
  when the bench is first created.

## Adding apps

List the apps in `development/apps.json`:

```json
[
  {
    "url": "https://github.com/frappe/erpnext.git",
    "branch": "version-15"
  }
]
```

Then run `python development/installer.py`. It fetches and installs anything
that is missing and leaves the rest alone.

## Private repositories

Do not put access tokens in `apps.json`: the file is tracked by git, and the
token is also saved in the cloned app's git configuration.

Use an SSH URL instead. VS Code forwards your local SSH agent into the
container, so your existing key works without copying it:

```json
[
  {
    "url": "git@github.com:MYACCOUNT/MYAPP.git",
    "branch": "main"
  }
]
```

Run `ssh -T git@github.com` once in a container terminal to accept the host
key, then run the installer.

## Installer options

`python development/installer.py --help` lists every option.

| Option | Default | Purpose |
| --- | --- | --- |
| `-j`, `--apps-json` | `apps.json` | Apps file, relative to `development/` |
| `-b`, `--bench-name` | `frappe-bench` | Bench directory in the repository root |
| `-s`, `--site-name` | `development.localhost` | Site to create |
| `-r`, `--frappe-repo` | `https://github.com/frappe/frappe` | Frappe repository |
| `-t`, `--frappe-branch` | `$FRAPPE_BRANCH` or `version-15` | Frappe branch |
| `-p`, `--py-version` | image default | pyenv Python version for the bench |
| `-a`, `--admin-password` | `admin` | Administrator password |
| `-d`, `--db-type` | `mariadb` | `mariadb` or `postgres` |
| `--db-root-password` | `$DB_ROOT_PASSWORD` | Database root password |
| `--force-site-creation` | off | Drop the site without a backup and recreate it |
| `-v`, `--verbose` | off | Verbose `bench init` |

To use PostgreSQL, uncomment the `postgresql` service and volume in
`.devcontainer/docker-compose.yml`, rebuild the container and pass
`--db-type postgres`.

## Starting again from scratch

1. Delete the `frappe-bench` directory.
2. Remove the database volume. Its name ends in `mariadb-data`:

   ```bash
   docker volume ls --filter name=mariadb-data
   docker volume rm <volume name>
   ```

3. Run **Dev Containers: Rebuild Container**.

## Defaults

| Setting | Value |
| --- | --- |
| Site | `development.localhost` |
| URL | <http://localhost:8000> |
| Admin user | `Administrator` |
| Admin password | `admin` |
| Database | MariaDB |
| Database root password | `superpassword` |

These credentials are for local development only. The ports are forwarded to
`localhost` by the IDE and are not published on your network.
