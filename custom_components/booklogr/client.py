"""Talks to BookLogr in the add-on."""

from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

PAGE = 100


class BookLogrError(Exception):
    """BookLogr couldn't be reached, or refused."""


class WrongToken(BookLogrError):
    """The add-on made a new token."""


class BookLogr:
    """The parts of BookLogr's API that are used here."""

    def __init__(self, session: ClientSession, host: str, port: int, token: str) -> None:
        """Remember where it is."""
        self._session = session
        self._url = f"http://{host}:{port}/v1"
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _ask(self, method: str, path: str, *, params: dict[str, Any] | None = None, body: Any = None, missing_ok: bool = False, seconds: int = 20) -> Any:
        try:
            async with self._session.request(
                method, f"{self._url}/{path}", params=params, json=body, headers=self._headers, timeout=ClientTimeout(total=seconds)
            ) as response:
                if response.status == 401:
                    raise WrongToken("BookLogr didn't accept the token")
                if response.status == 404 and missing_ok:
                    return None
                if response.status >= 400:
                    try:
                        why = (await response.json()).get("message")
                    except (ClientError, ValueError, AttributeError):
                        why = None
                    raise BookLogrError(why or f"BookLogr answered with error {response.status}")
                return await response.json()
        except (ClientError, TimeoutError, ValueError) as err:
            raise BookLogrError(f"BookLogr can't be reached: {err or type(err).__name__}") from err

    async def books(self) -> list[dict[str, Any]]:
        """Return every book, with its field values."""
        books: list[dict[str, Any]] = []
        page = 1
        while True:
            # Sorted by id-like creation time, so that a book added meanwhile can't push another off a page.
            answer = await self._ask("GET", "books", params={"limit": PAGE, "offset": page, "sort_by": "created_on"})
            books += answer["items"]
            if not answer["meta"]["has_next"]:
                return books
            page += 1

    async def look_up(self, isbn: str, seconds: int) -> dict[str, Any] | None:
        """Return what the online catalog says about an ISBN."""
        return await self._ask("GET", f"books/{isbn}", missing_ok=True, seconds=seconds)

    async def add(self, book: dict[str, Any]) -> int:
        """Add a book and return its id."""
        return (await self._ask("POST", "books", body=book))["id"]

    async def remove(self, book_id: int) -> None:
        """Remove a book."""
        await self._ask("DELETE", f"books/{book_id}")

    async def fields(self) -> list[dict[str, Any]]:
        """Return the custom fields."""
        return await self._ask("GET", "fields")

    async def add_field(self, name: str) -> dict[str, Any]:
        """Add a field to choose from a list."""
        return await self._ask("POST", "fields", body={"name": name, "field_type": "selection"})

    async def set_options(self, field_id: int, options: list[str]) -> None:
        """Replace a field's choices."""
        await self._ask("PATCH", f"fields/{field_id}", body={"options": options})

    async def set_value(self, book_id: int, field_id: int, value: str | None) -> None:
        """Set or clear a field on a book."""
        await self._ask("PATCH", f"books/{book_id}/field-values", body=[{"field_id": field_id, "value": value}])
