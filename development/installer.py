#!/usr/bin/env python3

import argparse
import json
import os
import re
import subprocess
import sys

RED = "\033[31m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"

# Compose service names, see .devcontainer/docker-compose.yml
DB_HOSTS = {"mariadb": "mariadb", "postgres": "postgresql"}
DB_ROOT_USERS = {"mariadb": "root", "postgres": "postgres"}
REDIS_CACHE = "redis://redis-cache:6379"
REDIS_QUEUE = "redis://redis-queue:6379"

SECRET_FLAGS = ("--db-root-password", "--admin-password")


class SetupError(Exception):
    """A setup step failed in a way the user has to fix."""


def info(message):
    print(f"{GREEN}{message}{RESET}", flush=True)


def note(message):
    print(f"{YELLOW}{message}{RESET}", flush=True)


def error(message):
    print(f"{RED}{message}{RESET}", file=sys.stderr, flush=True)


def redact(command):
    """Hide password values when a command is echoed to the terminal."""
    shown = []
    for part in command:
        flag = part.split("=", 1)[0]
        if flag in SECRET_FLAGS and "=" in part:
            shown.append(f"{flag}=***")
        else:
            shown.append(redact_url(part))
    return " ".join(shown)


def redact_url(url):
    """Hide credentials embedded in a URL (https://token@host/...)."""
    return re.sub(r"(://)[^@/]+@", r"\1***@", url)


def run(command, cwd, env=None, capture=False):
    """Run a command, streaming its output unless capture is set.

    Raises subprocess.CalledProcessError when the command fails.
    """
    note(f"$ {redact(command)}")
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    )


def get_args_parser():
    parser = argparse.ArgumentParser(
        description="Frappe bench setup for the dev container (safe to re-run)."
    )
    parser.add_argument(
        "-j",
        "--apps-json",
        default="apps.json",
        help="apps.json path, relative to this script (default: apps.json)",
    )
    parser.add_argument(
        "-b",
        "--bench-name",
        default="frappe-bench",
        help="bench directory, created in the repository root (default: frappe-bench)",
    )
    parser.add_argument(
        "-s",
        "--site-name",
        default="development.localhost",
        help="site name (default: development.localhost)",
    )
    parser.add_argument(
        "-r",
        "--frappe-repo",
        default="https://github.com/frappe/frappe",
        help="Frappe repository URL",
    )
    parser.add_argument(
        "-t",
        "--frappe-branch",
        default=os.environ.get("FRAPPE_BRANCH", "version-15"),
        help="Frappe branch (default: $FRAPPE_BRANCH or version-15)",
    )
    parser.add_argument(
        "-p",
        "--py-version",
        default=None,
        help="pyenv Python version for the bench virtualenv, e.g. 3.12 "
        "(default: the image default)",
    )
    parser.add_argument(
        "-a",
        "--admin-password",
        default="admin",
        help="Administrator password for the site (default: admin)",
    )
    parser.add_argument(
        "-d",
        "--db-type",
        default="mariadb",
        choices=sorted(DB_HOSTS),
        help="database type (default: mariadb)",
    )
    parser.add_argument(
        "--db-root-password",
        default=os.environ.get("DB_ROOT_PASSWORD", "superpassword"),
        help="database root password (default: $DB_ROOT_PASSWORD)",
    )
    parser.add_argument(
        "--force-site-creation",
        action="store_true",
        help="drop the site (without a backup) and create it again",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="pass --verbose to bench init",
    )
    return parser


def init_bench(args, bench_path):
    apps_dir = os.path.join(bench_path, "apps", "frappe")
    sites_dir = os.path.join(bench_path, "sites")

    if os.path.exists(bench_path):
        if not (os.path.isdir(apps_dir) and os.path.isdir(sites_dir)):
            raise SetupError(
                f"'{bench_path}' exists but is not a complete bench (an earlier "
                "run probably failed). Delete it and run the installer again."
            )
        note(f"Bench '{bench_path}' already exists, skipping bench init.")
        return

    info(f"Initialising bench in '{bench_path}' (this takes several minutes)...")
    env = os.environ.copy()
    if args.py_version:
        # pyenv shims pick the interpreter from this variable.
        env["PYENV_VERSION"] = args.py_version

    command = [
        "bench",
        "init",
        "--skip-redis-config-generation",
        f"--frappe-path={args.frappe_repo}",
        f"--frappe-branch={args.frappe_branch}",
    ]
    if args.verbose:
        command.append("--verbose")
    command.append(bench_path)

    run(command, cwd=os.path.dirname(bench_path), env=env)

    if not os.path.isdir(apps_dir):
        raise SetupError(
            f"bench init did not create '{bench_path}'. Fix the error above and retry."
        )


def configure_bench(args, bench_path):
    """Point the bench at the compose services. Must run before new-site."""
    info("Configuring bench...")
    settings = [
        ("db_host", DB_HOSTS[args.db_type], False),
        ("redis_cache", REDIS_CACHE, False),
        ("redis_queue", REDIS_QUEUE, False),
        # Kept for apps that still read the pre-v15 key.
        ("redis_socketio", REDIS_QUEUE, False),
        ("developer_mode", "1", True),
    ]
    for key, value, parse in settings:
        flags = "-gp" if parse else "-g"
        run(["bench", "set-config", flags, key, value], cwd=bench_path)


def site_exists(bench_path, site_name):
    return os.path.isfile(os.path.join(bench_path, "sites", site_name, "site_config.json"))


def create_site(args, bench_path):
    root_credentials = [
        f"--db-root-username={DB_ROOT_USERS[args.db_type]}",
        f"--db-root-password={args.db_root_password}",
    ]

    if site_exists(bench_path, args.site_name):
        if not args.force_site_creation:
            note(f"Site '{args.site_name}' already exists, skipping new-site.")
            run(["bench", "use", args.site_name], cwd=bench_path)
            return
        note(f"Dropping site '{args.site_name}' (--force-site-creation)...")
        run(
            ["bench", "drop-site", args.site_name, "--force", "--no-backup"]
            + root_credentials,
            cwd=bench_path,
        )

    info(f"Creating site '{args.site_name}'...")
    command = [
        "bench",
        "new-site",
        args.site_name,
        f"--db-type={args.db_type}",
        f"--db-host={DB_HOSTS[args.db_type]}",
        f"--admin-password={args.admin_password}",
        "--set-default",
    ] + root_credentials
    if args.db_type == "mariadb":
        command.append("--mariadb-user-host-login-scope=%")
    run(command, cwd=bench_path)


def normalise_url(url):
    """Reduce a git URL to host/path so https, ssh and token forms compare equal."""
    url = url.strip().lower()
    url = re.sub(r"^[a-z+]+://", "", url)
    url = re.sub(r"^[^@/]+@", "", url)
    url = url.replace(":", "/", 1) if "/" not in url.split(":", 1)[0] else url
    url = re.sub(r"\.git$", "", url.rstrip("/"))
    return url


def repo_name(url):
    return re.sub(r"\.git$", "", re.split(r"[/:]", url.rstrip("/"))[-1])


def list_app_dirs(bench_path):
    apps_dir = os.path.join(bench_path, "apps")
    return {
        name
        for name in os.listdir(apps_dir)
        if os.path.isdir(os.path.join(apps_dir, name)) and not name.startswith(".")
    }


def find_fetched_app(bench_path, url):
    """Return the app directory already cloned from url, or None.

    bench names the directory after the app, which is not always the
    repository name, so the git remotes are compared instead.
    """
    wanted = normalise_url(url)
    for name in sorted(list_app_dirs(bench_path)):
        app_path = os.path.join(bench_path, "apps", name)
        result = subprocess.run(
            ["git", "-C", app_path, "remote", "-v"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=False,
        )
        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and normalise_url(parts[1]) == wanted:
                return name
    guess = repo_name(url)
    return guess if guess in list_app_dirs(bench_path) else None


def installed_apps(bench_path, site_name):
    result = run(
        ["bench", "--site", site_name, "list-apps"], cwd=bench_path, capture=True
    )
    return {line.split()[0] for line in result.stdout.splitlines() if line.strip()}


def load_apps(args):
    apps_json = os.path.join(os.path.dirname(os.path.abspath(__file__)), args.apps_json)
    if not os.path.exists(apps_json):
        note(f"{apps_json} not found, no extra apps to install.")
        return []
    try:
        with open(apps_json, encoding="utf-8") as handle:
            apps = json.load(handle)
    except json.JSONDecodeError as exc:
        raise SetupError(f"{apps_json} is not valid JSON: {exc}") from exc
    if not isinstance(apps, list) or not all(
        isinstance(app, dict) and app.get("url") for app in apps
    ):
        raise SetupError(f'{apps_json} must be a list of {{"url": ..., "branch": ...}}.')
    return apps


def install_apps(args, bench_path):
    apps = load_apps(args)
    if not apps:
        note("No apps listed in apps.json.")
        return

    for app in apps:
        url, branch = app["url"], app.get("branch")
        name = find_fetched_app(bench_path, url)

        if name:
            note(f"App '{name}' is already in the bench, skipping get-app.")
        else:
            info(f"Getting app from {redact_url(url)}" + (f" ({branch})" if branch else ""))
            before = list_app_dirs(bench_path)
            command = ["bench", "get-app"]
            if branch:
                command += ["--branch", branch]
            command.append(url)
            run(command, cwd=bench_path)
            new_dirs = list_app_dirs(bench_path) - before
            if len(new_dirs) != 1:
                raise SetupError(
                    f"Could not tell which app 'bench get-app {redact_url(url)}' added "
                    f"(new directories: {sorted(new_dirs) or 'none'})."
                )
            name = new_dirs.pop()

        if name in installed_apps(bench_path, args.site_name):
            note(f"App '{name}' is already installed on '{args.site_name}'.")
        else:
            info(f"Installing '{name}' on '{args.site_name}'...")
            run(["bench", "--site", args.site_name, "install-app", name], cwd=bench_path)


def site_url():
    codespace = os.environ.get("CODESPACE_NAME")
    domain = os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN")
    if codespace and domain:
        return f"https://{codespace}-8000.{domain}"
    return "http://localhost:8000"


def main():
    args = get_args_parser().parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    bench_path = os.path.join(os.path.dirname(script_dir), args.bench_name)

    try:
        init_bench(args, bench_path)
        configure_bench(args, bench_path)
        create_site(args, bench_path)
        install_apps(args, bench_path)
    except subprocess.CalledProcessError as exc:
        error(f"\nSetup failed: command exited with code {exc.returncode}:")
        error(f"  {redact(exc.cmd)}")
        error("Fix the error above and run the installer again; finished steps are skipped.")
        return exc.returncode or 1
    except SetupError as exc:
        error(f"\nSetup failed: {exc}")
        return 1

    info("\nDevelopment environment is ready.")
    info(f"  Start the server:  cd {bench_path} && bench start")
    info(f"  Open the site:     {site_url()}")
    info(f"  Log in as:         Administrator / {args.admin_password}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
