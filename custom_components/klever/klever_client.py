# Versie: 0.1.1
"""BLE-verbinding met de Klever-fiets: connect, handshake, pollen en notificaties."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant

from .const import AUTH_TIMEOUT, POLL_INTERVAL, RX_UUID, TX_UUID
from .klever_protocol import (
    BIKE_INFO_REQUEST,
    DATA_REQUEST,
    build_challenge_response,
    build_start_auth,
    parse_data,
    printable,
)

_LOGGER = logging.getLogger(__name__)


class KleverBike:
    """Beheert één fiets: verbinden, authenticeren en data ontvangen."""

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        token: str,
        on_change: Callable[[dict[str, Any]], None],
    ) -> None:
        self._hass = hass
        self.address = address
        self._token = token
        self._on_change = on_change
        self._client: BleakClient | None = None
        self._authenticated = asyncio.Event()
        self._poll_task: asyncio.Task | None = None
        self._model = ""
        self._serial = ""
        self.data: dict[str, Any] = {}

    @property
    def is_authenticated(self) -> bool:
        return self._authenticated.is_set()

    async def async_connect(self) -> None:
        """Verbind via de dichtstbijzijnde Bluetooth-route (adapter of ESPHome-proxy)."""
        if self.is_authenticated:
            return

        device = bluetooth.async_ble_device_from_address(
            self._hass, self.address, connectable=True
        )
        if device is None:
            raise ConnectionError("Fiets niet in bereik")

        self._authenticated.clear()
        self._client = await establish_connection(
            BleakClient,
            device,
            self.address,
            disconnected_callback=self._handle_disconnect,
            max_attempts=3,
        )
        await self._client.start_notify(TX_UUID, self._handle_notify)
        await asyncio.sleep(0.1)
        await self._send(build_start_auth(self._token))

        try:
            await asyncio.wait_for(self._authenticated.wait(), AUTH_TIMEOUT)
        except TimeoutError as err:
            await self.async_disconnect()
            raise ConnectionError("Handshake time-out") from err

        self._poll_task = self._hass.async_create_background_task(
            self._poll_loop(), "klever_poll"
        )

    async def async_disconnect(self) -> None:
        if self._poll_task:
            self._poll_task.cancel()
            self._poll_task = None
        if self._client and self._client.is_connected:
            await self._client.disconnect()
        self._authenticated.clear()
        self._client = None

    async def _send(self, payload: bytes) -> None:
        if self._client is None or not self._client.is_connected:
            return
        try:
            await self._client.write_gatt_char(RX_UUID, payload, response=True)
        except BleakError as err:
            _LOGGER.debug("Schrijven mislukt: %s", err)

    async def _poll_loop(self) -> None:
        while True:
            await self._send(DATA_REQUEST)
            await asyncio.sleep(POLL_INTERVAL)

    def _handle_notify(self, _sender: Any, data: bytearray) -> None:
        frame = bytes(data)
        if len(frame) < 2:
            return
        b0, b1 = frame[0], frame[1]

        # Challenge van de fiets: beantwoorden
        if b0 == 0xD0:
            _LOGGER.debug("Challenge ontvangen, antwoord berekenen")
            self._hass.async_create_task(
                self._send(build_challenge_response(frame, self._token))
            )

        # Afgewezen
        elif b0 == 0xE0:
            _LOGGER.error("Fiets wees authenticatie af (E0 %02X). Controleer het token", b1)

        # Authenticatie geslaagd
        elif b0 == 0xC0 and b1 in (0x91, 0x06):
            _LOGGER.debug("Authenticatie geslaagd")
            self._authenticated.set()
            self._hass.async_create_task(self._send(BIKE_INFO_REQUEST))

        # Model en begin van serienummer
        elif b0 == 0x92 and b1 == 0x81 and len(frame) >= 14:
            self._model = printable(frame[2:14]).strip()
            self._serial = printable(frame[14:])

        # Rest van serienummer
        elif b0 == 0x46 and b1 == 0x01 and self._serial and len(frame) >= 8:
            self._serial += printable(frame[2:8])

        # Dataframe
        elif b0 == 0xD2 and b1 == 0x83:
            try:
                parsed = parse_data(frame[2:])
            except ValueError as err:
                _LOGGER.debug("Dataframe overgeslagen: %s", err)
                return
            self.data = {**parsed, "model": self._model, "serial": self._serial}
            self._on_change(self.data)

    def _handle_disconnect(self, _client: BleakClient) -> None:
        _LOGGER.info("Verbinding met fiets verbroken")
        self._authenticated.clear()
        if self._poll_task:
            self._poll_task.cancel()
            self._poll_task = None
        self._client = None
        self._on_change(self.data)
