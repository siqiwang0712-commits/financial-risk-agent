"""Same-origin gateway for personal sessions and streamed research."""

import asyncio
import base64
import hashlib
import json
import os
import re
import threading
import time
import urllib.request
from collections import OrderedDict
from contextlib import suppress
from functools import lru_cache
from queue import Empty, Queue

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse

from . import __version__
from .accounts import store
from .acquire import SelectionError
from .exports import export_response
from .llm import _NoCredentialRedirect
from .online import DisclosureProvider, analyze
from .xbrl import SecClient

app = FastAPI(version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
HEADERS = {
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Accel-Buffering": "no",
}
slots = threading.BoundedSemaphore(3)
lock = threading.Lock()
seen = OrderedDict()
hits = OrderedDict()
opener = urllib.request.build_opener(_NoCredentialRedirect())
next_request = 0.0


def contact():
    return os.getenv("FINRISK_SEC_USER_AGENT", "")


@lru_cache(maxsize=2)
def ticker_index(bucket):
    return SecClient(contact(), open_url=polite_open, max_retries=1).get_json(
        "https://www.sec.gov/files/company_tickers.json"
    )


def polite_open(req, timeout):
    global next_request
    with lock:
        now = time.monotonic()
        delay = max(0, next_request - now)
        next_request = now + delay + 0.25
    time.sleep(delay)
    return opener.open(req, timeout=min(timeout, 12))


class PublicSEC(SecClient):
    def get_json(self, url, cache_key=None):
        if url == "https://www.sec.gov/files/company_tickers.json":
            return ticker_index(int(time.time() // 3600))
        return super().get_json(url, cache_key)


def reserve(ip, token):
    now = time.monotonic()
    with lock:
        for cache, ttl in ((seen, 600), (hits, 60)):
            while cache and (
                len(cache) >= 4096 or next(iter(cache.values())) < now - ttl
            ):
                cache.popitem(last=False)
        if token in seen:
            return 409
        if sum(key[0] == ip for key in hits) >= 6 or not slots.acquire(False):
            return 429
        seen[token] = hits[(ip, token)] = now
    return 200


def response(message, status):
    return JSONResponse({"error": message}, status, headers=HEADERS)


@app.get("/api/online")
def health():
    return JSONResponse(
        {
            "ready": "@" in contact(),
            "version": __version__.rsplit(".", 1)[0],
            "runtime": __version__,
        },
        headers=HEADERS,
    )


def secure(request):
    host = request.headers.get("host", "")
    local = (
        request.url.scheme == "http"
        and host.split(":")[0] in {"localhost", "127.0.0.1"}
        and not os.getenv("VERCEL")
    )
    return not (
        request.headers.get("origin") != ("http://" if local else "https://") + host
        or (
            not local
            and request.headers.get("x-forwarded-proto", request.url.scheme) != "https"
        )
    )


def address(request):
    ip = request.headers.get("x-vercel-forwarded-for") if os.getenv("VERCEL") else None
    return (ip or request.client.host).split(",")[0]


@app.post("/api/account")
async def account(request: Request):
    if not secure(request) or request.headers.get("content-type") != "application/json":
        return response("Use the secure account page.", 403)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 2048:
            return response("Request too large.", 413)
        body.extend(chunk)
    try:
        data = json.loads(body)
        if not isinstance(data, dict) or any(
            not isinstance(v, (str, bool, int)) for v in data.values()
        ):
            raise ValueError
    except (ValueError, RecursionError):
        return response("Invalid request.", 400)
    finally:
        body.clear()
    try:
        payload, status, key = await asyncio.to_thread(
            store.account, request.cookies.get(store.COOKIE), address(request), data
        )
        if data.get("op") == "get" and status == 200:
            report = payload.pop("report")
            payload["files"] = await asyncio.to_thread(downloads, report)
        res = JSONResponse(jsonable_encoder(payload), status, headers=HEADERS)
        if status == 200:
            if key:
                res.set_cookie(
                    store.COOKIE,
                    key,
                    secure=True,
                    httponly=True,
                    samesite="strict",
                    max_age=86400,
                    path="/",
                )
            else:
                res.delete_cookie(
                    store.COOKIE, secure=True, httponly=True, samesite="strict"
                )
        return res
    except Exception as exc:  # noqa: BLE001 - redact account errors
        if os.getenv("VERCEL_ENV") == "preview":
            return JSONResponse(
                {
                    "error": "Account storage unavailable.",
                    "diagnostic": store.failure_code(exc),
                },
                503,
                headers=HEADERS,
            )
        return response(
            "Account storage unavailable. Public reports are still accessible.", 503
        )


def downloads(report):
    files = {}
    for k in ("json", "csv", "certificate", "pdf"):
        try:
            files[k] = base64.b64encode(export_response(report, k).body).decode("ascii")
        except Exception:
            if k != "pdf":
                raise
    return files


@app.post("/api/online")
async def online(request: Request):
    if not secure(request):
        return response("Use the secure analysis page.", 403)
    if "@" not in contact():
        return response("SEC access is not configured.", 503)
    if request.headers.get("content-type") != "application/json":
        return response("JSON required.", 415)
    try:
        owner = await asyncio.to_thread(
            store.principal, request.cookies.get(store.COOKIE)
        )
    except Exception:  # noqa: BLE001 - redact session errors
        return response("Account storage unavailable.", 503)
    if not owner:
        return response("Sign in before starting a review.", 401)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 2048:
            return response("Request too large.", 413)
        body.extend(chunk)
    try:
        data = json.loads(body)
        if not isinstance(data, dict) or set(data) != {
            "company",
            "year",
            "provider",
            "key",
        }:
            raise ValueError
        company = data["company"].strip()
        if re.search(r"sk-[a-zA-Z0-9_-]{20,}", company) or not re.fullmatch(
            r"[\w .&'(),/-]{1,100}", company
        ):
            raise ValueError
        year = data["year"]
        if year is not None and (type(year) is not int or not 1994 <= year <= 2100):
            raise ValueError
        provider = DisclosureProvider(data["provider"], data.pop("key"))
        token = request.headers.get("idempotency-key", "")
        if not re.fullmatch(
            r"[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}",
            token,
        ):
            raise ValueError
    except (ValueError, TypeError, AttributeError, RecursionError):
        return response("Check the key, company and period.", 400)
    finally:
        body.clear()
    ip = request.headers.get("x-vercel-forwarded-for") if os.getenv("VERCEL") else None
    code = reserve(hashlib.sha256((ip or request.client.host).encode()).digest(), token)
    if code != 200:
        provider.api_key = None
        return response(
            "Already submitted." if code == 409 else "Busy. Try again in one minute.",
            code,
        )
    try:
        status = await asyncio.to_thread(store.start, owner, token, company)
    except Exception:  # noqa: BLE001 - fail closed before billing
        status = 503
    if status != 200:
        slots.release()
        provider.api_key = None
        return response(
            {409: "Already submitted.", 429: "Please wait a minute."}.get(
                status, "Account storage unavailable."
            ),
            status,
        )
    queue = Queue()
    stop = threading.Event()

    def stage(name):
        if stop.is_set():
            raise InterruptedError
        try:
            if not store.update(owner, token, name):
                raise InterruptedError
        except InterruptedError:
            raise
        except Exception:  # noqa: BLE001, S110 - transient status write
            pass
        queue.put({"stage": name})

    def worker():
        try:
            client = PublicSEC(contact(), max_retries=1, open_url=polite_open)
            report = analyze(client, company, year, provider, stage)
            provider.api_key = None
            if stop.is_set():
                raise InterruptedError
            saved = False
            try:
                saved = bool(store.update(owner, token, "Completed", report))
            except Exception:  # noqa: BLE001, S110 - still deliver downloads
                pass
            files = downloads(report)
            result = json.dumps({"files": files, "saved": saved}, allow_nan=False)
            if len(result) > 4_000_000:
                raise SelectionError("Report exceeds the download limit.")
            queue.put(result)
        except InterruptedError:
            queue.put({"error": "Analysis cancelled."})
        except SelectionError as exc:
            queue.put({"error": str(exc)})
        except Exception:  # noqa: BLE001 - sanitize at public boundary
            queue.put(
                {
                    "error": "Unable to complete the SEC review. Check availability before retrying."
                }
            )
        finally:
            provider.api_key = None
            with suppress(Exception):
                store.update(owner, token, "Cancelled" if stop.is_set() else "Failed")
            slots.release()
            queue.put(None)

    try:
        threading.Thread(target=worker, daemon=True).start()
    except RuntimeError:
        provider.api_key = None
        slots.release()
        return response("Review service busy. Please try again.", 503)

    async def events():
        deadline = time.monotonic() + 160
        try:
            while time.monotonic() < deadline:
                try:
                    item = queue.get_nowait()
                except Empty:
                    await asyncio.sleep(0.12)
                    continue
                if item is None:
                    return
                yield (
                    item if isinstance(item, str) else json.dumps(item, allow_nan=False)
                ) + "\n"
            yield '{"error":"Review timed out. Check provider usage before resubmitting."}\n'
        finally:
            stop.set()

    return StreamingResponse(
        events(), media_type="application/x-ndjson", headers=HEADERS
    )
