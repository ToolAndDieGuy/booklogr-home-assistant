"""How the add-on's announcement becomes a connection. The rest is in end_to_end.py."""

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_HASSIO
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.booklogr import isbn
from custom_components.booklogr.client import BookLogrError, WrongToken

WHERE = {"host": "abc-booklogr", "port": 8100, "token": "one"}
CLIENT = "custom_components.booklogr.client.BookLogr"


@pytest.fixture(autouse=True)
def ours(enable_custom_integrations: None) -> None:
    """Let Home Assistant load the integration."""


def announcement(**changes: str) -> HassioServiceInfo:
    return HassioServiceInfo(config={**WHERE, **changes, "addon": "BookLogr"}, name="BookLogr", slug="abc_booklogr", uuid="1")


async def test_announced(hass: HomeAssistant) -> None:
    with patch(f"{CLIENT}.fields", AsyncMock(return_value=[])) as fields, patch(f"{CLIENT}.books", AsyncMock(return_value=[])):
        flow = await hass.config_entries.flow.async_init("booklogr", context={"source": SOURCE_HASSIO}, data=announcement())
        assert flow["step_id"] == "hassio_confirm"
        fields.side_effect = BookLogrError("not yet")
        flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
        assert flow["errors"] == {"base": "cannot_connect"}
        fields.side_effect = None
        flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
        await hass.async_block_till_done()
    assert flow["type"] is FlowResultType.CREATE_ENTRY
    assert flow["data"] == WHERE
    assert hass.states.get("sensor.booklogr_books").state == "0"


async def test_announced_again_with_a_new_token(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain="booklogr", unique_id="booklogr", data=WHERE)
    entry.add_to_hass(hass)
    with patch(f"{CLIENT}.fields", AsyncMock(return_value=[])), patch(f"{CLIENT}.books", AsyncMock(return_value=[])):
        flow = await hass.config_entries.flow.async_init("booklogr", context={"source": SOURCE_HASSIO}, data=announcement(token="two"))
        await hass.async_block_till_done()
    assert flow["reason"] == "already_configured"
    assert entry.data["token"] == "two"


async def test_wrong_token_asks_for_the_new_one(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain="booklogr", unique_id="booklogr", data=WHERE)
    entry.add_to_hass(hass)
    with patch(f"{CLIENT}.fields", AsyncMock(side_effect=WrongToken("no"))), patch(f"{CLIENT}.books", AsyncMock(return_value=[])):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    flow = hass.config_entries.flow.async_progress()[0]
    assert flow["step_id"] == "reauth_confirm"
    with patch(f"{CLIENT}.fields", AsyncMock(return_value=[])), patch(f"{CLIENT}.books", AsyncMock(return_value=[])):
        done = await hass.config_entries.flow.async_configure(flow["flow_id"], {"token": "two"})
        await hass.async_block_till_done()
    assert done["reason"] == "reauth_successful"
    assert entry.data == {**WHERE, "token": "two"}


@pytest.mark.parametrize(
    ("printed", "meant"),
    [
        ("0-547-92822-X", "9780547928227"),
        ("978 0 441 01359 3", "9780441013593"),
        ("9780441013594", None),
        ("0547928221", None),
        ("9790000000001", "9790000000001"),
        ("12345", None),
        ("", None),
    ],
)
def test_isbn(printed: str, meant: str | None) -> None:
    assert isbn.clean(printed) == meant
