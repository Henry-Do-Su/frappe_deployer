# Build a custom image

The official `frappe/erpnext` image contains Frappe and ERPNext only. To run
other apps in production, including your own, build an image that contains
them and use it in `production/production.yml`.

This repository no longer ships its own Containerfile. Images are built from
the maintained recipes in
[frappe_docker](https://github.com/frappe/frappe_docker), so you get upstream's
nginx configuration and security fixes without copying them here.

## Prerequisites

- Docker with BuildKit/Buildx (the default in current Docker releases).
- A registry to push to, such as GitHub Container Registry or Docker Hub.

## Steps

1. Clone this repository and the upstream build recipes for your Frappe
   version. Use the `version-15` branch for Frappe v15 and `main` for v16:

   ```bash
   git clone https://github.com/Henry-Do-Su/frappe_deployer
   cd frappe_deployer
   git clone --depth 1 --branch version-15 https://github.com/frappe/frappe_docker
   ```

   For a reproducible build, pin a release tag instead of a branch, for
   example `--branch 'v.4.4.0+f15'`. Tags are listed at
   <https://github.com/frappe/frappe_docker/tags>; the suffix is the Frappe
   major version.

2. Edit `production/apps.json` to list the apps to include. Use branches that
   match your Frappe version:

   ```json
   [
     {
       "url": "https://github.com/frappe/erpnext.git",
       "branch": "version-15"
     },
     {
       "url": "https://github.com/MYACCOUNT/MYAPP.git",
       "branch": "main"
     }
   ]
   ```

3. Build the image. `apps.json` is passed as a build secret, so it is not
   stored in the image:

   ```bash
   docker build \
     --build-arg=FRAPPE_PATH=https://github.com/frappe/frappe \
     --build-arg=FRAPPE_BRANCH=version-15 \
     --secret=id=apps_json,src=production/apps.json \
     --tag=ghcr.io/<USERNAME>/<IMAGE>:<TAG> \
     --file=frappe_docker/images/layered/Containerfile \
     frappe_docker
   ```

   Add `--no-cache` when you rebuild to pick up new commits on the same
   branches.

4. Push it:

   ```bash
   docker login ghcr.io
   docker push ghcr.io/<USERNAME>/<IMAGE>:<TAG>
   ```

5. Point the production stack at it in `production/.env`:

   ```dotenv
   IMAGE=ghcr.io/<USERNAME>/<IMAGE>
   IMAGE_TAG=<TAG>
   INSTALL_APPS=erpnext,myapp
   ```

   If the registry is private, run `docker login` on the server too.

Continue with the [production guide](production.md).

## Private app repositories

For a private repository, put a read-only access token in the URL in a copy of
`apps.json` that you do **not** commit:

```json
{ "url": "https://<TOKEN>@github.com/MYACCOUNT/MYAPP.git", "branch": "main" }
```

Because the file is mounted as a build secret and the recipe deletes each
app's `.git` directory, the token does not end up in the image or its history.
Never pass `apps.json` with `--build-arg`: build arguments are stored in the
image metadata.

## Other build options

The upstream recipes accept more build arguments (Python and Node versions,
wkhtmltopdf, and so on) and include a second recipe, `images/custom`, that
builds everything from a plain Python base image. See the
[frappe_docker build guide](https://github.com/frappe/frappe_docker/blob/main/docs/02-setup/02-build-setup.md).
