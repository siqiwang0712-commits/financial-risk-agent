"""Stateless browser gateway. Only the initiating response carries the report."""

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
from functools import lru_cache
from queue import Empty, Queue

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

from . import __version__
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


@app.post("/api/online")
async def online(request: Request):
    host = request.headers.get("host", "")
    local = host.split(":")[0] in {"localhost", "127.0.0.1"} and not os.getenv("VERCEL")
    if request.headers.get("origin") != ("http://" if local else "https://") + host or (
        not local
        and request.headers.get("x-forwarded-proto", request.url.scheme) != "https"
    ):
        return response("Use the secure analysis page.", 403)
    if "@" not in contact():
        return response("SEC access is not configured.", 503)
    if request.headers.get("content-type") != "application/json":
        return response("JSON required.", 415)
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
    queue = Queue()
    stop = threading.Event()

    def stage(name):
        if stop.is_set():
            raise InterruptedError
        queue.put({"stage": name})

    def worker():
        try:
            client = PublicSEC(contact(), max_retries=1, open_url=polite_open)
            report = analyze(client, company, year, provider, stage)
            provider.api_key = None
            files = {}
            for k in ("pdf", "csv", "json", "certificate"):
                if stop.is_set():
                    return
                files[k] = base64.b64encode(export_response(report, k).body).decode(
                    "ascii"
                )
            result = json.dumps({"files": files}, allow_nan=False)
            if len(result) > 4_000_000:
                raise SelectionError("Report exceeds the download limit.")
            queue.put(result)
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
