"""Deployment preflight for the prospective journal. Never expose DSNs or errors."""

import os
import time
from functools import lru_cache


def project_database():
    """The shared project URL is opt-in. Never use libpq defaults or local fallbacks."""
    import psycopg

    raw = os.getenv("DATABASE_URL", "")
    if not raw.startswith(("postgresql://", "postgres://")):
        return None
    fields = psycopg.conninfo.conninfo_to_dict(raw)
    host = fields.get("host", "")
    if (
        "." not in host
        or host.startswith(("127.", "/", "."))
        or host.endswith((".local", ".localhost", ".invalid"))
        or "," in host
        or not fields.get("dbname")
        or not fields.get("user")
    ):
        return None
    return psycopg.conninfo.make_conninfo(
        raw, sslmode="verify-full", sslrootcert="system", connect_timeout=3
    )


@lru_cache(maxsize=2)
def preflight(bucket):
    """Check the ability to host a private schema, without creating any objects."""
    try:
        import psycopg

        dsn = project_database()
        if not dsn:
            return "UNCONFIGURED"
        with psycopg.connect(dsn) as conn:
            conn.execute("SET TRANSACTION READ ONLY")
            conn.execute("SET LOCAL statement_timeout = '1500ms'")
            can_create, replica = conn.execute(
                "SELECT has_database_privilege(current_database(), 'CREATE'), pg_is_in_recovery()"
            ).fetchone()
            return "AVAILABLE" if can_create and not replica else "RESTRICTED"
    except Exception:  # noqa: BLE001 - no credential or driver details on the wire
        return "UNAVAILABLE"


def preview_probe():
    if (
        os.getenv("VERCEL_ENV") == "preview"
        and os.getenv("FINRISK_RECOVERY_MODE") == "probe"
    ):
        return preflight(int(time.monotonic() // 120))
    return None
