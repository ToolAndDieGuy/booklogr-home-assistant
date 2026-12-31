"""Actions for dashboards, scripts and voice."""

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
import probatio

from .const import DOMAIN, STATUSES
from .library import Library


def _library(hass: HomeAssistant) -> Library:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError("BookLogr isn't connected. Check that the add-on is running.")
    return entries[0].runtime_data


async def _find(call: ServiceCall) -> ServiceResponse:
    books = _library(call.hass).find(call.data.get("search"), call.data.get("shelf"), call.data["without_shelf"])
    return {"count": len(books), "books": [book.as_dict() for book in books]}


async def _add(call: ServiceCall) -> ServiceResponse:
    if not call.data.get("isbn") and not call.data.get("title"):
        raise ServiceValidationError("Give the ISBN, or the title.")
    book = {key: call.data[key] for key in ("isbn", "title", "author", "reading_status", "another_copy") if key in call.data}
    result = (await _library(call.hass).add([book], call.data.get("shelf"), call.data["new_shelf"]))[0]
    if result["result"] == "failed":
        raise ServiceValidationError(result["problem"])
    return result


async def _move(call: ServiceCall) -> ServiceResponse:
    books = await _library(call.hass).move(call.data["book_id"], call.data.get("shelf"), call.data["new_shelf"])
    return {"books": [book.as_dict() for book in books]}


@callback
def async_add_actions(hass: HomeAssistant) -> None:
    """Add them once. They say so when the add-on isn't there."""
    shelf = {probatio.Optional("shelf"): cv.string}
    new = {probatio.Optional("new_shelf", default=False): cv.boolean}
    hass.services.async_register(
        DOMAIN,
        "find_books",
        _find,
        probatio.Schema({probatio.Optional("search"): cv.string, **shelf, probatio.Optional("without_shelf", default=False): cv.boolean}),
        SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "add_book",
        _add,
        probatio.Schema(
            {
                probatio.Optional("isbn"): cv.string,
                probatio.Optional("title"): cv.string,
                probatio.Optional("author"): cv.string,
                probatio.Optional("reading_status"): probatio.In(STATUSES),
                probatio.Optional("another_copy"): cv.boolean,
                **shelf,
                **new,
            }
        ),
        SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "move_books",
        _move,
        probatio.Schema({probatio.Required("book_id"): probatio.All(cv.ensure_list, [cv.positive_int]), **shelf, **new}),
        SupportsResponse.OPTIONAL,
    )
