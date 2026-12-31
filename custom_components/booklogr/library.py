"""The books, and what can be done with them from Home Assistant."""

import asyncio
from collections import Counter
from dataclasses import dataclass, field
import re
from typing import Any, override

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from . import isbn
from .client import BookLogr, BookLogrError, WrongToken
from .const import LOGGER, NAME, SHELF, STATUSES, UPDATE_EVERY

type BookLogrEntry = ConfigEntry[Library]

# AI apps stop waiting after a minute, so slow catalog answers are left out instead of losing the whole call.
LOOK_UP_SECONDS = 35
LOOK_UPS_AT_ONCE = 5


@dataclass(frozen=True)
class Book:
    """One copy of a book."""

    id: int
    title: str
    subtitle: str | None
    author: str | None
    isbn: str
    status: str | None
    shelf: str | None

    def as_dict(self) -> dict[str, Any]:
        """Return it for an answer."""
        return {
            "id": self.id,
            "title": f"{self.title}: {self.subtitle}" if self.subtitle else self.title,
            "author": self.author,
            "isbn": None if self.isbn.startswith(isbn.NO_ISBN) else self.isbn,
            "reading_status": self.status,
            "shelf": self.shelf,
        }


@dataclass(frozen=True)
class Books:
    """Everything as it was last read."""

    books: list[Book] = field(default_factory=list)
    shelves: list[str] = field(default_factory=list)
    shelf_field: int | None = None

    def counts(self) -> dict[str, int]:
        """Return how many books are on each shelf, empty ones included."""
        count = Counter(book.shelf for book in self.books if book.shelf)
        return {shelf: count[shelf] for shelf in [*self.shelves, *sorted(set(count) - set(self.shelves))]}


def _words(text: str | None) -> list[str]:
    return re.findall(r"\w+", (text or "").casefold().replace("'", "").replace("’", ""))


def _same_title(one: str, other: str) -> bool:
    """True if one title starts with the other, so 'Dune' is 'Dune: Deluxe Edition' and not 'The Dunes'."""
    a, b = _words(one), _words(other)
    short = min(len(a), len(b))
    return short > 0 and a[:short] == b[:short]


class Library(DataUpdateCoordinator[Books]):
    """Reads the books now and then, and right after each change."""

    config_entry: BookLogrEntry

    def __init__(self, hass: HomeAssistant, entry: BookLogrEntry, client: BookLogr) -> None:
        """Set up the reading."""
        super().__init__(hass, LOGGER, config_entry=entry, name=NAME, update_interval=UPDATE_EVERY, always_update=False)
        self._client = client
        self._changing = asyncio.Lock()

    @override
    async def _async_update_data(self) -> Books:
        try:
            return await self._read()
        except WrongToken as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except BookLogrError as err:
            raise UpdateFailed(str(err)) from err

    async def _read(self) -> Books:
        fields, books = await asyncio.gather(self._client.fields(), self._client.books())
        shelf = next((field for field in fields if field["name"].casefold() == SHELF.casefold()), None)
        field_id = shelf["id"] if shelf else None
        return Books(
            books=[
                Book(
                    id=book["id"],
                    title=book["title"] or "",
                    subtitle=book["subtitle"] or None,
                    author=book["author"] or None,
                    isbn=book["isbn"] or "",
                    status=book["reading_status"],
                    shelf=next((value["value"] for value in book["field_values"] if value["field_id"] == field_id), None),
                )
                for book in books
            ],
            shelves=(shelf or {}).get("options") or [],
            shelf_field=field_id,
        )

    async def _fresh(self) -> Books:
        """Read again before a change, because someone may have changed it on the page."""
        self.async_set_updated_data(books := await self._read())
        return books

    async def _shelf(self, name: str, new_shelf: bool) -> str:
        """Return the shelf as it's already written, or make it if that was asked for."""
        name = " ".join(name.split())
        if not name:
            raise HomeAssistantError("The shelf needs a name.")
        books = self.data
        if known := next((shelf for shelf in books.shelves if shelf.casefold() == name.casefold()), None):
            return known
        if not new_shelf:
            there = f"The shelves are: {', '.join(books.shelves)}." if books.shelves else "There are no shelves yet."
            raise HomeAssistantError(f"There is no shelf called '{name}'. {there} To make it, set new_shelf.")
        field_id = books.shelf_field if books.shelf_field is not None else (await self._client.add_field(SHELF))["id"]
        await self._client.set_options(field_id, [*books.shelves, name])
        await self._fresh()
        return name

    def find(self, search: str | None = None, shelf: str | None = None, without_shelf: bool = False) -> list[Book]:
        """Return the books with all of the words in the title, author, ISBN or shelf."""
        words = _words(search)
        found = []
        for book in self.data.books:
            if shelf and (book.shelf or "").casefold() != shelf.strip().casefold():
                continue
            if without_shelf and book.shelf:
                continue
            text = " ".join(_words(" ".join(filter(None, (book.title, book.subtitle, book.author, book.isbn, book.shelf)))))
            if all(word in text for word in words):
                found.append(book)
        return sorted(found, key=lambda book: book.title.casefold())

    async def add(self, wanted: list[dict[str, Any]], shelf: str | None = None, new_shelf: bool = False) -> list[dict[str, Any]]:
        """Add books, and say for each what happened. One that fails doesn't stop the others."""
        try:
            async with self._changing:
                await self._fresh()
                on_shelf = await self._shelf(shelf, new_shelf) if shelf else None
                checked = [(book, isbn.clean(book["isbn"]) if book.get("isbn") else None) for book in wanted]
                catalog = await self._look_up([code for book, code in checked if code and not self._have(book, code)])
                results = []
                for book, code in checked:
                    try:
                        results.append(await self._add_one(book, code, catalog.get(code), on_shelf))
                    except BookLogrError as err:
                        results.append({"result": "failed", "title": book.get("title"), "problem": str(err)})
                await self._fresh()
        except BookLogrError as err:
            raise HomeAssistantError(str(err)) from err
        return results

    def _have(self, wanted: dict[str, Any], code: str | None) -> Book | None:
        """Return the copy that's already here."""
        if wanted.get("another_copy"):
            return None
        if code and (same := next((book for book in self.data.books if isbn.clean(book.isbn) == code), None)):
            return same
        if code or not wanted.get("title"):
            return None
        title, author = _words(wanted["title"]), _words(wanted.get("author"))
        for book in self.data.books:
            titles = (_words(book.title), _words(f"{book.title} {book.subtitle or ''}"))
            # "J.R.R. Tolkien" and "Tolkien" are the same person: compare the last names.
            if title in titles and (not author or not book.author or author[-1] == _words(book.author)[-1:][0]):
                return book
        return None

    async def _look_up(self, codes: list[str]) -> dict[str | None, dict[str, Any]]:
        """Ask the online catalog about several ISBNs at once, and make do with what arrives in time."""
        found: dict[str | None, dict[str, Any]] = {}
        gate = asyncio.Semaphore(LOOK_UPS_AT_ONCE)

        async def one(code: str) -> None:
            async with gate:
                try:
                    if answer := await self._client.look_up(code, LOOK_UP_SECONDS):
                        found[code] = answer
                except BookLogrError as err:
                    LOGGER.debug("No catalog answer for %s: %s", code, err)

        try:
            async with asyncio.timeout(LOOK_UP_SECONDS):
                await asyncio.gather(*(one(code) for code in dict.fromkeys(codes)))
        except TimeoutError:
            LOGGER.info("The online book catalog is slow, so some details are missing")
        return found

    async def _add_one(self, wanted: dict[str, Any], code: str | None, catalog: dict[str, Any] | None, shelf: str | None) -> dict[str, Any]:
        if wanted.get("isbn") and not code:
            return {"result": "failed", "title": wanted.get("title"), "problem": f"{wanted['isbn']} isn't a valid ISBN. A digit was probably misread."}
        if have := self._have(wanted, code):
            answer = {"result": "already here", **have.as_dict()}
            if shelf and have.shelf != shelf:
                await self._client.set_value(have.id, self._field(), shelf)
                answer |= {"shelf": shelf, "moved_from": have.shelf}
            return answer

        title = wanted.get("title") or (catalog or {}).get("title")
        if not title:
            return {"result": "failed", "isbn": code, "problem": "The online catalog doesn't know this ISBN, or didn't answer. Give the title too."}
        if catalog and catalog.get("title") and not _same_title(title, catalog["title"]):
            return {
                "result": "failed",
                "title": title,
                "isbn": code,
                "problem": f"That ISBN belongs to '{catalog['title']}' by {catalog.get('author')}. Find the right ISBN, or leave it out.",
            }
        catalog = catalog or {}
        author = wanted.get("author") or (None if catalog.get("author") == "Unknown" else catalog.get("author"))
        status = wanted.get("reading_status") or STATUSES[0]
        pages = catalog.get("total_pages") or 0
        new = {
            "title": title,
            "subtitle": catalog.get("subtitle"),
            "author": author,
            "isbn": code or isbn.made_up(),
            "description": catalog.get("description"),
            "total_pages": pages,
            "current_page": pages if status == "Read" else 0,
            "reading_status": status,
        }
        book_id = await self._client.add(new)
        book = Book(book_id, title, new["subtitle"], author, new["isbn"], status, shelf)
        # Known from here on, so the same book twice in one photo is added once.
        self.data.books.append(book)
        answer = {"result": "added", **book.as_dict(), "details_found": bool(catalog)}
        if shelf:
            try:
                await self._client.set_value(book_id, self._field(), shelf)
            except BookLogrError as err:
                answer |= {"shelf": None, "problem": f"It was added, but not put on the shelf: {err}"}
        return answer

    def _field(self) -> int:
        if self.data.shelf_field is None:
            raise BookLogrError("The Shelf field is gone. Add it in BookLogr's settings.")
        return self.data.shelf_field

    async def move(self, book_ids: list[int], shelf: str | None, new_shelf: bool = False) -> list[Book]:
        """Put books on a shelf, or take them off."""
        try:
            async with self._changing:
                here = {book.id for book in (await self._fresh()).books}
                if missing := [str(book_id) for book_id in book_ids if book_id not in here]:
                    raise HomeAssistantError(f"There is no book with id {', '.join(missing)}. Nothing was moved.")
                name = await self._shelf(shelf, new_shelf) if shelf else None
                for book_id in book_ids:
                    await self._client.set_value(book_id, self._field(), name)
                books = await self._fresh()
        except BookLogrError as err:
            raise HomeAssistantError(str(err)) from err
        return [book for book in books.books if book.id in book_ids]

    async def remove(self, book_id: int, title: str) -> Book:
        """Remove a book. The title has to match, so that a wrong number can't remove another one."""
        try:
            async with self._changing:
                book = next((book for book in (await self._fresh()).books if book.id == book_id), None)
                if book is None:
                    raise HomeAssistantError(f"There is no book with id {book_id}.")
                if not _same_title(book.title, title):
                    raise HomeAssistantError(f"Book {book_id} is '{book.title}', not '{title}'. Nothing was removed.")
                await self._client.remove(book_id)
                await self._fresh()
        except BookLogrError as err:
            raise HomeAssistantError(str(err)) from err
        return book
