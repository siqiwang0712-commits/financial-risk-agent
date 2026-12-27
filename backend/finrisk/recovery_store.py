"""PostgreSQL provisioning and readiness for the serverless annual gateway."""

import logging
import os
import re
import time
from functools import lru_cache

from .recovery_validation import PROTOCOL, SCHEMA, Unavailable, configured

WRITABLE = (
    "recovery_enroll_v1",
    "recovery_result_v1",
    "recovery_packet_v1",
    "recovery_release_v1",
)


def bootstrap(environment):
    """Run once as database owner, never through the public service."""
    if environment not in ("production", "preview"):
        raise ValueError("Unknown recovery environment")
    return [
        *SCHEMA,
        """CREATE TABLE IF NOT EXISTS recovery_install_v1 (
             singleton BOOLEAN PRIMARY KEY CHECK (singleton),
             environment TEXT NOT NULL, protocol TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS recovery_release_v1 (
             revision TEXT PRIMARY KEY, checked_at TIMESTAMPTZ NOT NULL DEFAULT now())""",
        f"""INSERT INTO recovery_install_v1 VALUES (true, '{environment}', '{PROTOCOL}')
             ON CONFLICT DO NOTHING""",
    ]


def grants():
    """Add inserts to an existing read-only service role, never operator writes."""
    return [
        "GRANT INSERT ON " + ", ".join(WRITABLE) + " TO recovery_ingest",
    ]


def validate_connection(query, environment):
    query("SET LOCAL search_path TO pg_catalog, public")
    identity = query(
        """SELECT environment, protocol, current_user FROM public.recovery_install_v1
        WHERE singleton"""
    ).fetchone()
    if identity != (environment, PROTOCOL, "recovery_ingest"):
        raise Unavailable("Wrong journal or runtime role")
    # Refuse a writer with operator or destructive permissions.
    permissions = query(
        """SELECT relname, has_table_privilege(oid, 'INSERT'),
              has_table_privilege(oid, 'UPDATE,DELETE,TRUNCATE'),
              has_table_privilege(oid, 'SELECT')
        FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='r'
        AND relname LIKE 'recovery_%'"""
    ).fetchall()
    allowed = set(WRITABLE) | {"recovery_review_v1", "recovery_install_v1"}
    if {name for name, *_ in permissions} != allowed or any(
        insert != (name in WRITABLE) or mutable or not read
        for name, insert, mutable, read in permissions
    ):
        raise Unavailable("Incorrect journal grants")


@lru_cache(maxsize=2)
def _ready(revision, bucket):
    try:
        journal = configured()
        if (
            not journal
            or not journal.deployment
            or not re.fullmatch("[a-f0-9]{40}", revision)
        ):
            logging.getLogger(__name__).warning(
                "Recovery environment or revision missing"
            )
            return False
        with journal.db() as query:
            query(
                "INSERT INTO recovery_release_v1 (revision) VALUES (?) ON CONFLICT DO NOTHING",
                (revision,),
            )
        # Reconnect so a rolled-back write cannot masquerade as durable readiness.
        with journal.db() as query:
            return bool(
                query(
                    "SELECT 1 FROM recovery_release_v1 WHERE revision=?", (revision,)
                ).fetchone()
            )
    except Unavailable as error:
        if not error.__cause__:
            logging.getLogger(__name__).warning("Recovery DSN missing or ambiguous")
        return False


def storage_ready():
    return _ready(os.getenv("VERCEL_GIT_COMMIT_SHA", ""), int(time.monotonic() // 300))
