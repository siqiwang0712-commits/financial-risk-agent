"""Start a loopback workspace. Provision individual identities outside HTTP."""

from __future__ import annotations

import argparse
import errno
import getpass
import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def private_file(path, value):
    temporary = path.with_suffix(".new")
    with temporary.open("x") as f:
        f.write(value)
    temporary.replace(path)


def bind_api(upstream: socket.socket, port=8000):
    """Reserve a loopback endpoint before the proxy receives any credentials."""
    try:
        upstream.bind(("127.0.0.1", port))
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        upstream.bind(("127.0.0.1", 0))
    return f"http://127.0.0.1:{upstream.getsockname()[1]}"


def preflight(home: Path) -> list[str]:
    """Inspect local prerequisites without provisioning a database or credentials."""
    issues = []
    if not shutil.which("node"):
        issues.append("Install Node.js 22 or 24.")
    if not (ROOT / "frontend/.next/standalone/server.js").is_file():
        issues.append("Run npm ci and npm run build in frontend.")
    if home.is_relative_to(ROOT) or (
        home.exists()
        and (
            not home.is_dir()
            or home.stat().st_mode & 0o077
            or home.stat().st_uid != os.getuid()
        )
    ):
        issues.append(
            "Set FINRISK_HOME to a private directory outside the checkout (0700)."
        )
    if not all(importlib.util.find_spec(m) for m in ("psycopg", "psycopg_pool")):
        issues.append(
            'Install the database driver with python -m pip install -c requirements.lock ".[postgres]".'
        )
    if not (os.getenv("DATABASE_URL") or os.getenv("DATABASE_URL_FILE")):
        try:
            subprocess.run(
                ["docker", "compose", "version"],
                capture_output=True,
                check=True,
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            issues.append(
                "Install Docker Compose v2 or configure an existing PostgreSQL database."
            )
    with socket.socket() as probe, socket.socket() as api:
        try:
            probe.bind(("127.0.0.1", 3000))
        except OSError:
            issues.append("Free local port 3000 before starting the workspace.")
        try:
            bind_api(api)
        except OSError:
            issues.append("Cannot reserve a loopback port for the private API.")
    return issues


def preview_pdf(path: Path, year: int):
    """Inspect a trusted local statement before any workspace or model request."""
    from finrisk.runtime import max_upload_bytes
    from finrisk.tools.ingestion import ingest_pdf

    if (
        path.suffix.lower() != ".pdf"
        or not path.is_file()
        or path.stat().st_size > max_upload_bytes()
    ):
        raise ValueError("Choose a readable PDF within the upload size limit.")
    with path.open("rb") as source:
        if not source.read(5) == b"%PDF-":
            raise ValueError("Expected a PDF file.")
    doc = ingest_pdf(path, "preview", year)
    print(
        "Local preview only. Check issuer, years, currency, scale and signs against the source."
    )
    for key, refs in sorted(doc["source_map"].items()):
        for ref in refs:
            print(
                f"{ref.fiscal_year}  {key}  {ref.value:,.10g}  {ref.unit or ''}  p.{ref.page}"
            )
    if doc["extraction"]["review_required"]:
        print("Manual review required. Some amounts could not be verified.")
        for issue in doc["extraction"]["review_issues"]:
            print(issue.get("line_item", ""), issue["reason"])


def main():
    from finrisk.enterprise.domain import Role
    from finrisk.enterprise.security import issue_api_key

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--offline", action="store_true", help="Disable hosted model calls."
    )
    parser.add_argument(
        "--member", default="owner", help="Provision an additional member on startup."
    )
    parser.add_argument(
        "--role", choices=[r.value for r in Role if r != Role.ADMIN], default="analyst"
    )
    parser.add_argument(
        "--rotate", help="Replace a member login and revoke their previous access key"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="Check local prerequisites and exit."
    )
    mode.add_argument(
        "--preview-pdf",
        type=Path,
        help="Preview a trusted local PDF without starting services.",
    )
    parser.add_argument(
        "--year", type=int, help="Statement period end year for a PDF preview."
    )
    args = parser.parse_args()
    if args.preview_pdf:
        if not args.year or not 1900 <= args.year <= 2100:
            parser.error("Supply --year with the statement period end year.")
        try:
            preview_pdf(args.preview_pdf, args.year)
        except (ValueError, OSError, RuntimeError) as exc:
            parser.error(str(exc))
        return
    if args.year is not None:
        parser.error("--year requires --preview-pdf.")
    if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", args.member):
        parser.error("Invalid member name")
    os.chdir(ROOT)
    os.umask(0o077)
    home = Path(
        os.getenv("FINRISK_HOME", Path.home() / ".local/share/finrisk")
    ).resolve()
    if args.check:
        problems = preflight(home)
        if problems:
            raise SystemExit("\n".join(problems))
        print(
            "Local prerequisites found. Start with python -m scripts.workspace --offline"
        )
        return
    if home.is_relative_to(ROOT):
        parser.error("Keep workspace secrets outside the checkout")
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    if home.stat().st_mode & 0o077 or home.stat().st_uid != os.getuid():
        parser.error("Use a private directory with mode 0700")
    web = ROOT / "frontend"
    server = web / ".next/standalone"
    if not (server / "server.js").exists():
        parser.error("Run npm ci and npm run build in frontend first.")
    os.environ.update(
        FINRISK_ENABLE_ORG_BOOTSTRAP="0",
        FINRISK_LLM_PROVIDER="mock" if args.offline else "openai",
    )
    if not args.offline and not (
        os.getenv("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY_FILE")
    ):
        key = getpass.getpass("OpenAI key (this process only): ").strip()
        if not key:
            parser.error("Provide a model key or use --offline")
        os.environ["OPENAI_API_KEY"] = key
    if not (os.getenv("DATABASE_URL") or os.getenv("DATABASE_URL_FILE")):
        password = home / "postgres"
        if not password.exists():
            private_file(password, secrets.token_urlsafe(32))
        secret = password.read_text()
        subprocess.run(
            [
                "docker",
                "compose",
                "-p",
                "finrisk-personal",
                "up",
                "-d",
                "--wait",
                "postgres",
            ],
            env={
                "PATH": os.environ["PATH"],
                "HOME": str(Path.home()),
                "POSTGRES_PASSWORD": secret,
            },
            check=True,
        )
        os.environ.update(
            DATABASE_URL=f"postgresql://finrisk:{secret}@127.0.0.1:55432/finrisk",
            FINRISK_AUTO_MIGRATE="1",
        )
    import uvicorn
    from finrisk import api

    registry = home / "members.json"
    members = json.loads(registry.read_text()) if registry.exists() else {}
    store = api.credential_store
    if not members:
        org = api.enterprise_service.create_organization("Personal workspace", "owner")
        raw, cred = issue_api_key(org.id, "owner", Role.ADMIN)
        store.register(cred)
        members["owner"] = raw
        private_file(registry, json.dumps(members))
    admin = store.authenticate(members["owner"])
    if admin.role != Role.ADMIN:
        parser.error("Invalid owner credential")
    if args.member not in members:
        raw, cred = issue_api_key(admin.organization_id, args.member, Role(args.role))
        store.register(cred)
        members[args.member] = raw
        private_file(registry, json.dumps(members))
    if args.rotate:
        if args.rotate not in members:
            parser.error("Unknown member")
        members[args.rotate] = store.rotate(members[args.rotate].split("_")[1])[0]
        private_file(registry, json.dumps(members))
    logins = {}
    for name, raw in members.items():
        actor = store.authenticate(raw)
        if actor.organization_id != admin.organization_id or actor.user_id != name:
            parser.error("Invalid membership")
        login = home / (name + ".login")
        if not login.exists() or name == args.rotate:
            private_file(login, secrets.token_urlsafe(32))
        logins[hashlib.sha256(login.read_bytes()).hexdigest()] = raw
    for folder in (".next/static", "public"):
        if (web / folder).exists():
            shutil.copytree(web / folder, server / folder, dirs_exist_ok=True)
    env = {
        "PATH": os.environ["PATH"],
        "HOSTNAME": "127.0.0.1",
        "PORT": "3000",
        "NODE_ENV": "production",
        "FINRISK_WORKSPACE_ORIGIN": "http://127.0.0.1:3000",
        "FINRISK_MEMBERS": json.dumps(logins),
    }
    for field in ("FINRISK_MAX_UPLOAD_BYTES", "FINRISK_ANALYSIS_TIMEOUT_SECONDS"):
        if field in os.environ:
            env[field] = os.environ[field]
    print(
        f"Open http://127.0.0.1:3000/workbench • Private sign-in file: {home / (args.member + '.login')}",
        flush=True,
    )
    with socket.socket() as upstream:
        env["FINRISK_API_UPSTREAM"] = bind_api(upstream)
        print("Local API", env["FINRISK_API_UPSTREAM"], flush=True)
        node = subprocess.Popen(["node", "server.js"], cwd=server, env=env)
        try:
            uvicorn.Server(uvicorn.Config(api.app, access_log=False)).run(
                sockets=[upstream]
            )
        finally:
            node.terminate()
            node.wait(timeout=10)


if __name__ == "__main__":
    main()
