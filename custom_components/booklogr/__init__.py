"""BookLogr in Home Assistant: counts, shelves, and tools for adding books."""

from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, llm
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .actions import async_add_actions
from .client import BookLogr
from .const import DOMAIN
from .library import BookLogrEntry, Library
from .llm_api import BookLogrAPI

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Add the actions."""
    async_add_actions(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: BookLogrEntry) -> bool:
    """Connect to the add-on."""
    client = BookLogr(async_get_clientsession(hass), entry.data[CONF_HOST], entry.data[CONF_PORT], entry.data[CONF_TOKEN])
    entry.runtime_data = library = Library(hass, entry, client)
    await library.async_config_entry_first_refresh()
    entry.async_on_unload(llm.async_register_api(hass, BookLogrAPI(hass, library)))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BookLogrEntry) -> bool:
    """Disconnect."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
