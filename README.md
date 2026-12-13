# frappe_deployer

A ready-to-use development container and a single-file production stack for
[Frappe Framework](https://frappe.io/framework) apps such as ERPNext and your
own custom apps.

- **Develop:** open the repository in VS Code or a JetBrains IDE and get a
  working bench, site and dev server without installing anything but Docker.
- **Deploy:** one Compose file runs Frappe, MariaDB and Redis behind Traefik
  with automatic HTTPS.

It builds on the official [frappe_docker](https://github.com/frappe/frappe_docker)
images and aims to be the short, opinionated path through them.

## Quick start

### Development

```bash
git clone https://github.com/Henry-Do-Su/frappe_deployer
code frappe_deployer
```

Run **Dev Containers: Reopen in Container**. The first start takes several
minutes while it creates the bench. Then open <http://localhost:8000> and log
in as `Administrator` / `admin`.

Full guide: [Development environment](./documentation/development.md)

### Production

```bash
cd production
cp .env.example .env && chmod 600 .env   # then edit .env
docker compose -p production -f production.yml up -d
```

Full guide: [Production environment](./documentation/production.md)

## Supported versions

| Component | Default | Notes |
| --- | --- | --- |
| Frappe / ERPNext | v15 | v16 works by changing the branch or image tag, see the guides |
| MariaDB | 11.8 | |
| Redis | 8.6 | |
| Traefik | 3.x | Production only |

## Contents

### `.devcontainer/`

- `devcontainer.json`: dev container definition for VS Code and JetBrains
  IDEs. Runs the installer on first start and forwards the dev ports.
- `docker-compose.yml`: the development services (bench container, MariaDB,
  Redis).

### `development/`

- `apps.json`: apps to install in the development bench.
- `installer.py`: creates the bench and site and installs the apps. Safe to
  re-run.

### `production/`

- `production.yml`: the production Compose stack.
- `.env.example`: template for your `.env` (which is git-ignored).
- `apps.json`: apps to include when you build a custom image.

### `.github/`

- `workflows/ci.yml`: validates the Compose files and builds the development
  environment end to end, on every change and once a week.

## Documentation

- [Development environment](./documentation/development.md)
- [Building a custom image](./documentation/image_build.md)
- [Production environment](./documentation/production.md)

## Acknowledgments

This project builds upon [Frappe Docker](https://github.com/frappe/frappe_docker)
by Frappe Technologies Pvt. Ltd., which is licensed under the MIT License.
Special thanks to the contributors of Frappe Docker for their valuable work.
