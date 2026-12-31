"""Tells Home Assistant where BookLogr is, so that the integration can set itself up."""

import json
import os
from pathlib import Path
import socket
import time
import urllib.request

PORT = 8100


def main() -> None:
    for _ in range(60):
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=5).close()
            break
        except OSError:
            time.sleep(1)
    else:
        print("BookLogr didn't answer in time")
        return

    print("BookLogr is ready")
    if not (supervisor := os.environ.get("SUPERVISOR_TOKEN")):
        return
    where = {"host": socket.gethostname(), "port": PORT, "token": Path("/data/api_token").read_text().strip()}
    request = urllib.request.Request(
        "http://supervisor/discovery",
        data=json.dumps({"service": "booklogr", "config": where}).encode(),
        headers={"Authorization": f"Bearer {supervisor}", "Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request, timeout=30).close()
        print("Told Home Assistant where to find it")
    except OSError as err:
        print(f"Couldn't tell Home Assistant where to find it: {err}")


main()
