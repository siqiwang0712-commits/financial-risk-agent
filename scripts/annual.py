"""Run the public annual review UI and Python gateway together on loopback."""

import os
import shutil
import socket
import subprocess
from pathlib import Path


def main():
    import uvicorn

    web = Path(__file__).resolve().parents[1] / "frontend"
    node = shutil.which("node")
    script = web / "node_modules/next/dist/bin/next"
    if not node or not script.is_file():
        raise SystemExit("Install Node.js 22 or 24 and run npm ci --prefix frontend.")
    if os.getenv("VERCEL"):
        raise SystemExit("This development launcher is for localhost only.")
    if "@" not in os.getenv("FINRISK_SEC_USER_AGENT", ""):
        print(
            "Samples available. For live SEC access set FINRISK_SEC_USER_AGENT with a monitored contact."
        )
    os.environ["FINRISK_LOCAL_ANNUAL"] = "1"
    if not os.getenv("FINRISK_RECOVERY_DSN") and not os.getenv("FINRISK_RECOVERY_DB"):
        folder = web.parent / ".runtime"
        folder.mkdir(mode=0o700, exist_ok=True)
        os.environ["FINRISK_RECOVERY_DB"] = str(folder / "annual-recovery.sqlite")
    # Bind before starting the web process. Never forward a key to an occupied port.
    with socket.socket() as upstream:
        upstream.bind(("127.0.0.1", 8011))
        server = uvicorn.Server(uvicorn.Config("finrisk.gateway:app", access_log=False))
        env = {
            k: os.environ[k]
            for k in ("PATH", "HOME", "SYSTEMROOT", "FINRISK_LOCAL_ANNUAL")
            if k in os.environ
        }
        env["NEXT_TELEMETRY_DISABLED"] = "1"
        with subprocess.Popen(
            [node, str(script), "dev", "-H", "127.0.0.1", "-p", "3000"],
            cwd=web,
            env=env,
        ) as ui:
            try:
                server.run(sockets=[upstream])
            except KeyboardInterrupt:
                pass
            finally:
                ui.terminate()


if __name__ == "__main__":
    main()
