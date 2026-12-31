"""How many books there are."""

from typing import Any, override

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME
from .library import BookLogrEntry, Library

PARALLEL_UPDATES = 0
# The entity's key, and the reading status it counts. None counts them all.
COUNTS = {"books": None, "to_be_read": "To be read", "reading": "Currently reading", "read": "Read"}


async def async_setup_entry(hass: HomeAssistant, entry: BookLogrEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    """Add the counts."""
    async_add_entities(BookCount(entry.runtime_data, entry.entry_id, key, status) for key, status in COUNTS.items())


class BookCount(CoordinatorEntity[Library], SensorEntity):
    """A number of books."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, library: Library, entry_id: str, key: str, status: str | None) -> None:
        """Count one status, or all."""
        super().__init__(library)
        self._status = status
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)}, name=NAME, entry_type=DeviceEntryType.SERVICE)

    @property
    @override
    def native_value(self) -> int:
        """Return the number."""
        books = self.coordinator.data.books
        return len(books) if self._status is None else sum(book.status == self._status for book in books)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Say how many are on each shelf."""
        if self._status is not None:
            return None
        data = self.coordinator.data
        return {"shelves": data.counts(), "without_a_shelf": sum(book.shelf is None for book in data.books)}
