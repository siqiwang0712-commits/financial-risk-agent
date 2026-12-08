"""Exercise the disposable localhost Compose stack with its own Caddy root."""

import json
import secrets
import ssl
import subprocess
import sys
import time
from http.cookiejar import CookieJar
from urllib.request import HTTPCookieProcessor, HTTPSHandler, Request, build_opener


def main():
    ctx = ssl.create_default_context(cafile=sys.argv[1])
    client = build_opener(HTTPSHandler(context=ctx), HTTPCookieProcessor(CookieJar()))
    origin = "https://localhost"

    def call(op, **fields):
        req = Request(
            origin + "/api/account",
            data=json.dumps({"op": op, **fields}).encode(),
            headers={"Origin": origin, "Content-Type": "application/json"},
        )
        with client.open(req, timeout=10) as res:
            return json.load(res)

    username = "smoke_" + secrets.token_hex(6)
    password = secrets.token_urlsafe(30)
    assert client.open(origin + "/examples", timeout=15).status == 200
    assert call("signup", username=username, password=password, consent=True)[
        "recovery"
    ]
    assert call("watch", symbol="MSFT")["watchlist"] == ["MSFT"]
    call("logout")
    subprocess.run(
        [
            "docker",
            "compose",
            "-f",
            "docker-compose.personal.yml",
            "restart",
            "db",
            "gateway",
        ],
        check=True,
    )
    for _ in range(40):
        try:
            with client.open(origin + "/api/online", timeout=3) as res:
                if json.load(res)["ready"]:
                    break
        except OSError:
            time.sleep(2)
    assert call("login", username=username, password=password)["username"] == username
    assert call("session")["watchlist"] == ["MSFT"]
    call("delete-account", current=password)
    print("Personal Compose signup, restart, login, persistence and deletion passed.")


if __name__ == "__main__":
    main()
