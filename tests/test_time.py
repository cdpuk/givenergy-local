"""Charge/discharge slot 1 time entities: one register per end, write-safe, HHMM encoded."""

from datetime import time
from unittest.mock import AsyncMock, MagicMock

from givenergy_modbus.model import TimeSlot
from givenergy_modbus.model.manifest import WRITE_SAFE_SINGLE_PHASE
from givenergy_modbus.pdu.write_registers import WriteHoldingRegisterRequest
import pytest

from custom_components.givenergy_local.time import (
    _GENERIC_ENTITIES,
    InverterTimeslotSensor,
)

_REGISTERS = {
    "charge_slot_1_start": 94,
    "charge_slot_1_end": 95,
    "discharge_slot_1_start": 56,
    "discharge_slot_1_end": 57,
}
_BY_KEY = {d.key: d for d in _GENERIC_ENTITIES}


def _sensor(key: str, **inverter: object) -> InverterTimeslotSensor:
    coordinator = MagicMock()
    coordinator.data.inverter.serial_number = "SD12345678"
    for name, value in inverter.items():
        setattr(coordinator.data.inverter, name, value)
    coordinator.execute = AsyncMock()
    return InverterTimeslotSensor(coordinator, MagicMock(), _BY_KEY[key])


def test_slot_entities_defined() -> None:
    """Both ends of charge and discharge slot 1 are exposed."""
    assert set(_BY_KEY) == set(_REGISTERS)


@pytest.mark.parametrize(("key", "register"), _REGISTERS.items())
async def test_slot_entity_writes_one_safe_register(key: str, register: int) -> None:
    """Setting one end writes only that end's register, HHMM encoded."""
    sensor = _sensor(key)
    execute = sensor.coordinator.execute
    assert isinstance(execute, AsyncMock)

    await sensor.async_set_value(time(23, 30))

    execute.assert_awaited_once()
    assert execute.await_args is not None
    (requests,) = execute.await_args.args
    assert len(requests) == 1
    request = requests[0]
    assert isinstance(request, WriteHoldingRegisterRequest)
    assert (request.register, request.value) == (register, 2330)
    assert request.register in WRITE_SAFE_SINGLE_PHASE


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("charge_slot_1_start", time(4, 0)),
        ("charge_slot_1_end", time(7, 0)),
        ("discharge_slot_1_start", time(16, 0)),
        ("discharge_slot_1_end", time(19, 0)),
    ],
)
def test_slot_entity_reads_its_end(key: str, expected: time) -> None:
    """Each entity reports its own end of the slot."""
    sensor = _sensor(
        key,
        charge_slot_1=TimeSlot(start=time(4, 0), end=time(7, 0)),
        discharge_slot_1=TimeSlot(start=time(16, 0), end=time(19, 0)),
    )
    assert sensor.native_value == expected


def test_slot_entity_unknown_without_slot() -> None:
    """A slot the library could not decode leaves the entity unknown."""
    assert _sensor("charge_slot_1_start", charge_slot_1=None).native_value is None
