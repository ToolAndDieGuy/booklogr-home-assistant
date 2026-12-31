"""Uses the integration on the throwaway Home Assistant the way a person and an AI app do.

bash tests/start.sh && docker exec -i test-home python - < tests/end_to_end.py
"""

import asyncio
import json
from pathlib import Path

from aiohttp import ClientSession

HOME = "http://127.0.0.1:8123"
CLIENT = f"{HOME}/"


async def main() -> None:
    async with ClientSession() as web:
        ask = web.post
        user = {"client_id": CLIENT, "name": "Test", "username": "test", "password": "pretend-password", "language": "en"}
        code = (await (await ask(f"{HOME}/api/onboarding/users", json=user)).json())["auth_code"]
        token = (await (await ask(f"{HOME}/auth/token", data={"client_id": CLIENT, "grant_type": "authorization_code", "code": code})).json())["access_token"]
        Path("/config/token").write_text(token)
        web.headers["Authorization"] = f"Bearer {token}"

        async def post(path: str, body: dict, expect: int = 200) -> dict:
            async with web.post(f"{HOME}/api/{path}", json=body) as answer:
                text = await answer.text()
                assert answer.status == expect, (path, answer.status, text)
                return json.loads(text) if text.startswith(("{", "[")) else {"text": text}

        async def set_up(domain: str, data: dict | None) -> dict:
            flow = await post("config/config_entries/flow", {"handler": domain})
            return await post(f"config/config_entries/flow/{flow['flow_id']}", data or {})

        # The add-on answers only to whoever has the token, and only on the right door.
        where = json.loads((Path("/config/discovery.json")).read_text())
        assert where["service"] == "booklogr"
        there = where["config"]
        addon = f"http://{there['host']}"
        async with web.get(f"{addon}:8100/v1/books", headers={"Authorization": "Bearer wrong"}) as answer:
            assert answer.status == 401
        for path in ("/", "/api/v1/books"):
            async with web.get(f"{addon}:8099{path}", headers={"Host": "test-booklogr:8100", "X-Forwarded-For": "172.30.32.2"}) as answer:
                assert answer.status == 403, answer.status
        print("Only the right callers get in")

        assert (await set_up("booklogr", {**there, "token": "wrong"}))["errors"] == {"base": "invalid_auth"}
        assert (await set_up("booklogr", {**there, "port": 9}))["errors"] == {"base": "cannot_connect"}
        assert (await set_up("booklogr", there))["type"] == "create_entry"
        await set_up("mcp_server", None)

        async def tool(name: str, args: dict | None = None) -> dict:
            body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args or {}}}
            async with web.post(f"{HOME}/api/mcp/booklogr", json=body, headers={"Accept": "application/json"}) as answer:
                got = await answer.json()
            assert "result" in got, got
            result = json.loads(got["result"]["content"][0]["text"])
            return result.get("data", result) if isinstance(result, dict) else result

        async with web.post(f"{HOME}/api/mcp/booklogr", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers={"Accept": "application/json"}) as answer:
            tools = (await answer.json())["result"]["tools"]
        assert [each["name"] for each in tools] == ["get_shelves", "find_books", "add_books", "move_books", "remove_book"]
        print("An AI app sees", len(tools), "tools")

        assert await tool("get_shelves") == {"books": 0, "shelves": {}, "without_a_shelf": 0}
        photo = [
            {"title": "The Hobbit", "author": "J.R.R. Tolkien", "isbn": "0-547-92822-X"},
            {"title": "Dune", "isbn": "9780441013593"},
            {"title": "The Odyssey", "isbn": "9780140449137"},
            {"title": "Emma", "author": "Jane Austen", "isbn": "9780316769488"},
            {"title": "Grandma's Cookbook"},
            {"title": "Dune", "isbn": "978-0-441-01359-3"},
            {"title": "A Book The Catalog Lacks", "isbn": "9780306406157"},
        ]
        assert "There is no shelf called" in str(await tool("add_books", {"books": photo, "shelf": "Living room, top"}))
        assert (await tool("get_shelves"))["books"] == 0
        added = (await tool("add_books", {"books": photo, "shelf": "Living room, top", "new_shelf": True}))["books"]
        assert [book["result"] for book in added] == ["added", "added", "failed", "failed", "added", "already here", "added"], added
        assert "isn't a valid ISBN" in added[2]["problem"]
        assert "belongs to 'The Catcher in the Rye'" in added[3]["problem"]
        assert added[0]["isbn"] == "9780547928227"
        assert added[1]["author"] == "Frank Herbert"
        assert added[4]["isbn"] is None
        assert [book["details_found"] for book in added if book["result"] == "added"] == [True, True, False, False]
        assert await tool("get_shelves") == {"books": 4, "shelves": {"Living room, top": 4}, "without_a_shelf": 0}
        print("A photo's books are added, and misread ISBNs are caught")

        again = (await tool("add_books", {"books": [{"title": "Grandmas cookbook"}, {"title": "The Hobbit", "isbn": "9780547928227", "another_copy": True}], "shelf": "LIVING ROOM, top"}))["books"]
        assert [book["result"] for book in again] == ["already here", "added"], again
        both = await tool("find_books", {"search": "hobbit"})
        assert both["count"] == 2
        second = max(book["id"] for book in both["books"])
        moved = (await tool("move_books", {"book_ids": [second], "shelf": "Bedroom", "new_shelf": True}))["books"]
        assert [book["shelf"] for book in moved] == ["Bedroom"]
        assert "no book with id 999" in str(await tool("move_books", {"book_ids": [second, 999], "shelf": "Bedroom"}))
        assert (await tool("find_books", {"search": "tolkien bedroom"}))["count"] == 1
        assert "Nothing was removed" in str(await tool("remove_book", {"book_id": second, "title": "Dune"}))
        assert (await tool("remove_book", {"book_id": second, "title": "The Hobbit"}))["removed"]["id"] == second

        # The next book gets the removed one's number. It must not get its shelf too.
        fresh = (await tool("add_books", {"books": [{"title": "The Odyssey", "isbn": "9780140449136"}]}))["books"][0]
        assert fresh["id"] == second, fresh
        assert (await tool("find_books", {"without_shelf": True}))["books"] == [
            {"id": second, "title": "The Odyssey: Penguin Classics", "author": "Homer", "isbn": "9780140449136", "reading_status": "To be read", "shelf": None}
        ]
        print("Books are found, moved and removed")

        found = await post("services/booklogr/find_books?return_response", {"search": "dune"})
        assert found["service_response"]["books"][0]["shelf"] == "Living room, top"
        by_isbn = await post("services/booklogr/add_book?return_response", {"isbn": "9780316769488", "shelf": "Bedroom", "reading_status": "Read"})
        assert by_isbn["service_response"]["title"] == "The Catcher in the Rye"
        await post("services/booklogr/add_book", {"isbn": "9780316769489"}, expect=400)

        # Enough that reading them takes more than one page.
        for start in range(0, 120, 25):
            many = [{"title": f"Volume {number}"} for number in range(start, min(start + 25, 120))]
            assert all(book["result"] == "added" for book in (await tool("add_books", {"books": many, "shelf": "Bedroom"}))["books"])
        async with web.get(f"{HOME}/api/states") as answer:
            states = {state["entity_id"]: state for state in await answer.json()}
        books = states["sensor.booklogr_books"]
        assert books["state"] == "126", books
        assert books["attributes"]["shelves"] == {"Living room, top": 4, "Bedroom": 121}
        assert books["attributes"]["without_a_shelf"] == 1
        assert states["sensor.booklogr_read"]["state"] == "1"
        print("Actions and sensors work, with", books["state"], "books")


asyncio.run(main())
