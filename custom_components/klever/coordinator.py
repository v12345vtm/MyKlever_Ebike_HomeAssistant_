# Versie: 0.1.1
"""DataUpdateCoordinator: houdt de fiets bij en levert data aan de entiteiten."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from bleak.exc import BleakError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_ADDRESS, DOMAIN, PAIR_TOKEN, UPDATE_INTERVAL
from .klever_client import KleverBike

_LOGGER = logging.getLogger(__name__)


class KleverCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.bike = KleverBike(
            hass, entry.data[CONF_ADDRESS], PAIR_TOKEN, self._handle_change
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=UPDATE_INTERVAL),
        )

    def _handle_change(self, data: dict[str, Any]) -> None:
        """Wordt aangeroepen door de BLE-client bij nieuwe data of verbreking."""
        self.async_set_updated_data(data)

    async def _async_update_data(self) -> dict[str, Any]:
        if not self.bike.is_authenticated:
            try:
                await self.bike.async_connect()
            except (ConnectionError, BleakError, TimeoutError) as err:
                raise UpdateFailed(f"Fiets niet bereikbaar: {err}") from err
        return self.bike.data
