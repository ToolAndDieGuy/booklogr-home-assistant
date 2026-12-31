"""The book tools offered to AI apps such as Claude.

Home Assistant's own MCP server gives every registered tool set its own address, so an app
connected to /api/mcp/booklogr is offered these tools and no others.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import llm
import probatio

from .const import DOMAIN, MOST_AT_ONCE, NAME, STATUSES
from .library import Library

PROMPT = (
    "BookLogr lists the books this household owns and the shelf each one is on. When you read books from a photo, look up each ISBN "
    "online first and match the edition as well as you can. Never guess: if you can't read a spine, say which one and leave it out. "
    "Ask which shelf a photo shows if nobody said."
)
MOST_FOUND = 200


def _text(most: int) -> Any:
    return probatio.All(str, probatio.Length(min=1, max=most))


SHELF = _text(80)
NEW_SHELF = probatio.Optional("new_shelf", description="True makes the shelf. Only when get_shelves doesn't have it under another spelling.", default=False)
BOOK_ID = probatio.All(probatio.Coerce(int), probatio.Range(min=1))


@dataclass(frozen=True)
class Spec:
    """One tool: what it's called, what it takes and what it runs."""

    name: str
    title: str
    description: str
    parameters: probatio.Schema
    run: Callable[[Library, dict[str, Any]], Awaitable[dict[str, Any]]]
    writes: bool = True
    removes: bool = False


async def _shelves(library: Library, args: dict[str, Any]) -> dict[str, Any]:
    data = library.data
    return {"books": len(data.books), "shelves": data.counts(), "without_a_shelf": sum(book.shelf is None for book in data.books)}


async def _find(library: Library, args: dict[str, Any]) -> dict[str, Any]:
    books = library.find(args.get("search"), args.get("shelf"), args["without_shelf"])
    return {"count": len(books), "books": [book.as_dict() for book in books[:MOST_FOUND]], "more": len(books) > MOST_FOUND}


async def _add(library: Library, args: dict[str, Any]) -> dict[str, Any]:
    return {"books": await library.add(args["books"], args.get("shelf"), args["new_shelf"])}


async def _move(library: Library, args: dict[str, Any]) -> dict[str, Any]:
    return {"books": [book.as_dict() for book in await library.move(args["book_ids"], args.get("shelf"), args["new_shelf"])]}


async def _remove(library: Library, args: dict[str, Any]) -> dict[str, Any]:
    return {"removed": (await library.remove(args["book_id"], args["title"])).as_dict()}


SPECS = (
    Spec("get_shelves", "See the shelves", "Every shelf with how many books are on it.", probatio.Schema({}), _shelves, writes=False),
    Spec(
        "find_books",
        "Find books",
        "Finds books by words from the title, author, ISBN or shelf, with their ids. Without a search it returns them all, up to 200.",
        probatio.Schema(
            {
                probatio.Optional("search", description="All of the words have to match."): _text(200),
                probatio.Optional("shelf", description="Only this shelf. The exact name."): SHELF,
                probatio.Optional("without_shelf", description="True for books that aren't on a shelf yet.", default=False): bool,
            }
        ),
        _find,
        writes=False,
    ),
    Spec(
        "add_books",
        "Add books",
        f"Adds up to {MOST_AT_ONCE} books, all on one shelf. Give the ISBN whenever you can find it: the cover, page count and description come from it. "
        "A book that's already here isn't added again, only moved to the shelf. The answer says what happened to each book. "
        "One that failed can be sent again; the others are saved.",
        probatio.Schema(
            {
                probatio.Required("books"): probatio.All(
                    [
                        {
                            probatio.Required("title", description="As on the book."): _text(300),
                            probatio.Optional("author"): _text(200),
                            probatio.Optional("isbn", description="ISBN-10 or ISBN-13. Leave it out if the book has none, or you can't find it. Never make one up."): _text(20),
                            probatio.Optional("reading_status", description="Only if they said. Otherwise it's To be read."): probatio.In(STATUSES),
                            probatio.Optional("another_copy", description="True adds a second copy of a book that's already here.", default=False): bool,
                        }
                    ],
                    probatio.Length(min=1, max=MOST_AT_ONCE),
                ),
                probatio.Optional("shelf", description="Where the books are, as get_shelves has it."): SHELF,
                NEW_SHELF: bool,
            }
        ),
        _add,
    ),
    Spec(
        "move_books",
        "Move books",
        "Puts books on another shelf. All of them move, or none if an id is wrong.",
        probatio.Schema(
            {
                probatio.Required("book_ids", description="From find_books."): probatio.All([BOOK_ID], probatio.Length(min=1, max=200)),
                probatio.Optional("shelf", description="Leave it out to take them off their shelf."): SHELF,
                NEW_SHELF: bool,
            }
        ),
        _move,
    ),
    Spec(
        "remove_book",
        "Remove a book",
        "Removes one book with its notes and reading history. It can't be undone. Only when someone asked for it, or to fix a book you just added wrong.",
        probatio.Schema({probatio.Required("book_id", description="From find_books."): BOOK_ID, probatio.Required("title", description="Its title, to be sure."): _text(300)}),
        _remove,
        removes=True,
    ),
)


class BookTool(llm.Tool):
    """A tool that reads or changes the books."""

    integration = DOMAIN

    def __init__(self, spec: Spec, library: Library) -> None:
        """Take over the description."""
        self.name, self.title, self.description, self.parameters = spec.name, spec.title, spec.description, spec.parameters
        self.annotations = llm.ToolAnnotations(read_only=not spec.writes, destructive=spec.removes, idempotent=not spec.removes, open_world=False)
        self._run = spec.run
        self._library = library

    @override
    async def async_call(self, hass: HomeAssistant, tool_input: llm.ToolInput, llm_context: llm.LLMContext) -> llm.ToolResult:
        """Check what was sent and run it."""
        try:
            return llm.ToolResult(data=await self._run(self._library, self.parameters(tool_input.tool_args)))
        except (HomeAssistantError, probatio.Invalid) as err:
            return llm.ToolResult(data={"error": str(err)}, error=True)


class BookLogrAPI(llm.API):
    """The book tools."""

    def __init__(self, hass: HomeAssistant, library: Library) -> None:
        """Make the tools."""
        super().__init__(hass=hass, id=DOMAIN, name=NAME)
        self._tools: list[llm.Tool] = [BookTool(spec, library) for spec in SPECS]

    @override
    async def async_get_api_instance(self, llm_context: llm.LLMContext) -> llm.APIInstance:
        """Return the tools."""
        return llm.APIInstance(api=self, api_prompt=PROMPT, llm_context=llm_context, tools=list(self._tools))
