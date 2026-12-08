"""Django sessions and owner-filtered persistence. Never accepts a model credential."""

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from contextlib import contextmanager
from datetime import timedelta
from functools import lru_cache

COOKIE = "__Host-fr6"
_LOCK = threading.Lock()


@lru_cache(maxsize=1)
def setup():
    import django

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "finrisk.accounts.settings")
    django.setup()
    from django.core.management import call_command
    from django.db import connection, transaction

    with transaction.atomic(), connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(610061)")
        cur.execute("SELECT current_schema()")
        if cur.fetchone()[0] != "finrisk_v06":
            cur.execute("CREATE SCHEMA IF NOT EXISTS finrisk_v06")
        cur.execute("SELECT current_schema()")
        if cur.fetchone()[0] != "finrisk_v06":
            raise RuntimeError("Invalid account schema")
        # Also apply subsequent migrations when the initial table already exists.
        call_command("migrate", interactive=False, verbosity=0)


@contextmanager
def connection_scope():
    from django.db import connections

    try:
        with _LOCK:
            setup()
        yield
    finally:
        connections.close_all()


def session(key):
    from django.contrib.auth import get_user
    from django.contrib.sessions.backends.db import SessionStore
    from django.http import HttpRequest

    req = HttpRequest()
    req.session = SessionStore(key)
    req.user = get_user(req)
    return req


def principal(key):
    if not key:
        return None
    with connection_scope():
        return session(key).user.pk


def throttle(ip, action, limit):
    from django.conf import settings
    from django.db.models import F
    from django.utils.timezone import now

    from .models import Bucket

    minute = int(time.time() // 60)
    key = hmac.new(
        settings.SECRET_KEY.encode(), f"{action}/{ip}/{minute}".encode(), hashlib.sha256
    ).hexdigest()
    Bucket.objects.filter(created__lt=now() - timedelta(minutes=3)).delete()
    Bucket.objects.get_or_create(key=key)
    return bool(
        Bucket.objects.filter(key=key, count__lt=limit).update(count=F("count") + 1)
    )


def account(key, ip, data):
    with connection_scope():
        return dispatch(session(key), ip, data)


def dispatch(req, ip, data):
    from django.contrib.auth import (
        authenticate,
        login,
        logout,
        update_session_auth_hash,
    )
    from django.contrib.auth.hashers import check_password, make_password
    from django.contrib.auth.models import User
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    from django.db import IntegrityError, transaction
    from django.utils.timezone import now

    from ..investigation import check_record
    from .models import Job, Profile, Watch

    u = req.user
    op = data.get("op")

    def reply(payload, status=200):
        return payload, status, req.session.session_key

    def fail():
        return reply({"error": "Check your account details and try again."}, 400)

    if op in ("signup", "login", "recover", "password", "delete-account"):
        if not throttle(ip, "identity", 10):
            return reply({"error": "Try again in a minute."}, 429)
        name = data.get("username", "").strip().lower()
        password = data.get("password", "")
        if not isinstance(password, str) or len(password) > 256:
            return fail()
        if op in ("signup", "login", "recover") and not re.fullmatch(
            r"[a-z0-9_]{3,32}", name
        ):
            return fail()
        if op in ("signup", "password", "recover"):
            try:
                validate_password(password, User(username=name) if name else u)
            except ValidationError:
                return reply(
                    {
                        "error": "Use at least 12 characters and avoid common passwords or your username."
                    },
                    400,
                )
        if op == "signup":
            if data.get("consent") is not True:
                return fail()
            code = secrets.token_urlsafe(24)
            try:
                with transaction.atomic():
                    user = User.objects.create_user(username=name, password=password)
                    Profile.objects.create(user=user, recovery=make_password(code))
            except IntegrityError:
                return fail()
            login(req, user)
            req.session.save()
            return reply({"username": name, "recovery": code})
        if op == "login":
            user = authenticate(username=name, password=password)
            if not user:
                return fail()
            login(req, user)
            req.session.save()
            return reply({"username": name})
        if op == "recover":
            with transaction.atomic():
                row = (
                    Profile.objects.select_for_update()
                    .filter(user__username=name)
                    .first()
                )
                if not row or not check_password(
                    data.get("recovery", ""), row.recovery
                ):
                    return fail()
                code = secrets.token_urlsafe(24)
                row.recovery = make_password(code)
                row.save()
                row.user.set_password(password)
                row.user.save()
            logout(req)
            return reply({"recovery": code})
    if not u.is_authenticated:
        return reply({"error": "Sign in to continue."}, 401)
    jobs = Job.objects.filter(owner=u)
    watch = Watch.objects.filter(owner=u)
    if op == "logout":
        logout(req)
        return reply({"ok": True})
    if op in ("password", "delete-account"):
        if not u.check_password(data.get("current", "")):
            return fail()
        if op == "delete-account":
            logout(req)
            u.delete()
        else:
            u.set_password(password)
            u.save()
            update_session_auth_hash(req, u)
            req.session.save()
        return reply({"ok": True})
    if op in ("watch", "unwatch"):
        symbol = data.get("symbol", "").strip().upper()
        if not re.fullmatch(r"[A-Z0-9.-]{1,12}", symbol):
            return fail()
        if op == "watch" and watch.count() < 100:
            watch.get_or_create(owner=u, symbol=symbol)
        elif op == "unwatch":
            watch.filter(symbol=symbol).delete()
        else:
            return fail()
    elif op in ("get", "remove", "cancel"):
        if not str(data.get("id", "")).isdigit() or len(str(data["id"])) > 18:
            return fail()
        row = jobs.filter(pk=data["id"])
        item = row.first()
        if not item:
            return reply({"error": "No such assessment."}, 404)
        if op == "remove":
            row.delete()
        if op == "cancel":
            row.filter(record="").update(stage="Cancelled")
        if op == "get":
            if not item.record:
                return fail()
            r = json.loads(item.record)
            if not check_record(r):
                raise ValueError("Integrity failure")
            return reply({"report": r})
    elif op not in ("session", "export"):
        return fail()
    jobs.filter(record="", updated__lt=now() - timedelta(minutes=5)).exclude(
        stage__in=["Cancelled", "Failed"]
    ).update(stage="Interrupted")
    jobs.filter(record="", updated__lt=now() - timedelta(days=7)).delete()
    req.session.save()
    result = {
        "username": u.username,
        "watchlist": list(watch.values_list("symbol", flat=True)),
        "jobs": list(
            jobs.order_by("-created").values(
                "id", "company", "stage", "rating", "score", "created"
            )[:500]
        ),
    }
    if op == "export":
        result["reports"] = [
            json.loads(r)
            for r in jobs.exclude(record="").values_list("record", flat=True)
        ]
        result["accepted"] = u.profile.accepted
    return reply(result)


def start(owner, token, company):
    from django.db import IntegrityError

    with connection_scope():
        from .models import Job

        if not throttle(str(owner), "analysis", 6):
            return 429
        try:
            Job.objects.create(owner_id=owner, token=token, company=company)
        except IntegrityError:
            return 409
        return 200


def update(owner, token, stage, report=None):
    with connection_scope():
        from django.utils.timezone import now

        from .models import Job

        data = {"stage": stage, "updated": now()}
        if report:
            risk = report["risk_assessment"]
            data.update(
                company=report["company"]["name"],
                record=json.dumps(report, allow_nan=False),
                rating=risk["rating"],
                score=risk["score"],
            )
        return (
            Job.objects.filter(owner_id=owner, token=token, record="")
            .exclude(stage="Cancelled")
            .update(**data)
        )


def failure_code(exc):
    """Fixed operational categories only. Never return exception text, hosts or DSNs."""
    if len(os.getenv("FINRISK_ACCOUNT_SECRET", "")) < 40:
        return "signing-config"
    url = os.getenv("FINRISK_ACCOUNTS_DATABASE_URL") or os.getenv("DATABASE_URL", "")
    if not url.startswith(("postgres://", "postgresql://")):
        return "postgres-config"
    if isinstance(exc, ImportError):
        return "runtime-dependency"
    cause = exc.__cause__ or exc
    code = getattr(cause, "sqlstate", "") or ""
    if code == "42501":
        return "schema-permissions"
    if code.startswith("28"):
        return "authentication"
    detail = str(cause).lower()
    for key, patterns in {
        "name-resolution": (
            "resolve host",
            "translate host",
            "name resolution",
            "name or service",
        ),
        "authentication": (
            "password authentication",
            "authentication failed",
            "no password",
        ),
        "tls": ("certificate", "ssl error", "ssl connection"),
        "connection-options": (
            "startup parameter",
            "unsupported option",
            "invalid connection option",
        ),
        "connection": (
            "connection refused",
            "timeout",
            "network is unreachable",
            "could not connect",
        ),
        "migration": ("schema", "relation ", "migration"),
    }.items():
        if any(pattern in detail for pattern in patterns):
            return key
    return "storage"
