"""Browser gateway with an optional recovery journal. Only the initiating response carries the report."""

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
from .acquire import ALIASES, SelectionError
from .exports import export_response
from .llm import _NoCredentialRedirect
from .online import DisclosureProvider, analyze
from .recovery_store import storage_ready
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
directory_lock = threading.Lock()


def contact():
    return os.getenv("FINRISK_SEC_USER_AGENT", "")


@lru_cache(maxsize=2)
def _load_tickers(bucket):
    return SecClient(contact(), open_url=polite_open, max_retries=1).get_json(
        "https://www.sec.gov/files/company_tickers.json"
    )


def ticker_index(bucket):
    # Coalesce a cold-start burst before the first cached directory is available.
    with directory_lock:
        return _load_tickers(bucket)


def polite_open(req, timeout):
    global next_request
    with lock:
        now = time.monotonic()
        delay = max(0, next_request - now)
        next_request = now + delay + 0.25
    time.sleep(delay)
    return opener.open(req, timeout=min(timeout, 12))


class PublicSEC(SecClient):
    prospective = True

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
def health(directory: bool = False, recovery: bool = False):
    if recovery:
        ready = storage_ready()
        return JSONResponse(
            {"storage": "READY" if ready else "UNAVAILABLE"},
            status_code=200 if ready else 503,
            headers=HEADERS,
        )
    if directory:
        if "@" not in contact():
            return response("SEC access is not configured.", 503)
        try:
            # Serve a public, bounded index. Keystrokes never leave the browser.
            entries = ticker_index(int(time.time() // 3600))
            companies = [
                [r["ticker"], r["title"], str(r["cik_str"]).zfill(10)]
                for r in entries.values()
            ]
            if not companies or len(companies) > 50000:
                return response("Ticker index unavailable.", 503)
            return JSONResponse(
                {"companies": companies, "aliases": ALIASES},
                headers={"Cache-Control": "public, max-age=3600"},
            )
        except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError):
            return response("Ticker index unavailable.", 503)
    return JSONResponse(
        {
            "basic": True,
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
    origin = ("http://" if local else "https://") + host
    if local and host == "127.0.0.1:8011" and os.getenv("FINRISK_LOCAL_ANNUAL") == "1":
        origin = "http://127.0.0.1:3000"
    if request.headers.get("origin") != origin or (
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
        if not isinstance(data, dict) or not isinstance(data.get("company"), str):
            raise TypeError
        company = data["company"].strip()
        if re.search(r"sk-[a-zA-Z0-9_-]{20,}", company) or not re.fullmatch(
            r"[\w .&'(),/-]{1,100}", company
        ):
            return response("Check the company name or ticker.", 400)
        year = data.get("year")
        if year is not None and (type(year) is not int or not 1994 <= year <= 2100):
            return response("Check the period end year.", 400)
        # Two disjoint schemas. Never interpret an incomplete paid request as free.
        provider = None
        snapshot = data.get("snapshot")
        if set(data) in (
            {"company", "year", "key", "provider"},
            {"company", "year", "key", "provider", "snapshot"},
        ):
            if "snapshot" in data and not re.fullmatch(r"[a-f0-9]{64}", snapshot):
                raise ValueError
            provider = DisclosureProvider(data["provider"], data.pop("key"))
        elif set(data) not in ({"company"}, {"company", "year"}):
            raise ValueError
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

    def forget_key():
        if provider is not None:
            provider.api_key = None

    if code != 200:
        forget_key()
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
            report = analyze(client, company, year, provider, stage, snapshot=snapshot)
            forget_key()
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
            forget_key()
            slots.release()
            queue.put(None)

    try:
        threading.Thread(target=worker, daemon=True).start()
    except RuntimeError:
        forget_key()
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
            yield (
                json.dumps(
                    {
                        "error": "Review timed out. Check provider usage before resubmitting."
                        if provider
                        else "Review timed out."
                    }
                )
                + "\n"
            )
        finally:
            stop.set()

    return StreamingResponse(
        events(), media_type="application/x-ndjson", headers=HEADERS
    )
