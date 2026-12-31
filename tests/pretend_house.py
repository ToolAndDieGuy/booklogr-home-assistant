"""Stands in for Home Assistant's Supervisor, its sidebar proxy and the online book catalog.

Runs at 172.30.32.2, the address the add-on trusts. Everything here is made up, and nothing goes online.
"""

import json
from pathlib import Path

from aiohttp import ClientSession, web

ADDON = "http://test-booklogr:8099"
INGRESS = "/api/hassio_ingress/pretend-Token_1"
CATALOG = {
    "9780547928227": ("The Hobbit", None, "J.R.R. Tolkien", 300),
    "9780441013593": ("Dune", None, "Frank Herbert", 604),
    "9780140449136": ("The Odyssey", "Penguin Classics", "Homer", 541),
    "9780316769488": ("The Catcher in the Rye", None, "J.D. Salinger", 277),
}


async def discovery(request: web.Request) -> web.Response:
    assert request.headers["Authorization"] == "Bearer pretend-supervisor"
    Path("/shared/discovery.json").write_text(json.dumps(await request.json()))
    return web.json_response({"result": "ok", "data": {"uuid": "1"}})


async def edition(request: web.Request) -> web.Response:
    if not (book := CATALOG.get(request.match_info["isbn"])):
        return web.json_response({"message": "Not found"}, status=404)
    title, subtitle, author, pages = book
    return web.json_response({"title": title, "subtitle": subtitle, "author_names": [author], "number_of_pages": pages})


async def search(request: web.Request) -> web.Response:
    return web.json_response([{"isbn_13": [isbn], "title": book[0], "author_names": [book[2]]} for isbn, book in CATALOG.items()])


async def sidebar(request: web.Request) -> web.Response:
    headers = {key: value for key, value in request.headers.items() if key.lower() not in ("host", "content-length", "accept-encoding")}
    headers["X-Ingress-Path"] = INGRESS
    url = ADDON + str(request.rel_url).removeprefix(INGRESS)
    async with ClientSession(auto_decompress=False) as session, session.request(request.method, url, headers=headers, data=await request.read()) as answer:
        keep = {key: value for key, value in answer.headers.items() if key.lower() in ("content-type", "cache-control", "content-encoding")}
        return web.Response(status=answer.status, body=await answer.read(), headers=keep)


app = web.Application(client_max_size=32 * 1024**2)
app.router.add_post("/discovery", discovery)
app.router.add_get("/v1/edition/{isbn}", edition)
app.router.add_get("/v1/search/{words}", search)
app.router.add_route("*", INGRESS + "/{path:.*}", sidebar)
web.run_app(app, port=80)
