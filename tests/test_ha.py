"""Load the custom component in Home Assistant Core with a fake cloud."""

import shutil
from pathlib import Path

import pytest
from homeassistant import bootstrap, config_entries, loader
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.cherubini_ora.api import (
    CONTROL,
    DASHBOARD,
    LOGIN,
    STATUS,
    MetaClient,
)

DOMAIN = "cherubini_ora"


def row(name, uid, position=99):
    return {
        "uid": uid,
        "vid": "vendor",
        "pid": "product",
        "hid": "house",
        "deviceType": "WIFI",
        "deviceHostName": name,
        "additional": {"epName": name},
        "interface": {"interfaceType": "app", "statusData": {"state": position}},
    }


@pytest.mark.asyncio
async def test_core(tmp_path, monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "custom_components"
    shutil.copytree(folder, tmp_path / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    hass.config.skip_pip = True
    loader.async_setup(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await bootstrap.async_load_base_functionality(hass)
    requests = []
    motors = [row("ORA_000001", "one"), row("ORA_000002", "two")]

    async def fake(self, path, body, token, base):
        requests.append((path, body))
        if path == LOGIN:
            return {"userId": "test", "widToken": "session"}
        assert token == "session"
        if path == STATUS:
            return {"status": "ok"}
        if path == DASHBOARD:
            return motors
        assert path == CONTROL
        return {}

    monkeypatch.setattr(
        "custom_components.cherubini_ora.async_get_clientsession", lambda hass: None
    )
    monkeypatch.setattr(MetaClient, "_post", fake)
    try:
        assert await async_setup_component(hass, "homeassistant", {})
        flow = hass.config_entries.flow
        form = await flow.async_init(DOMAIN, context={"source": "user"})
        assert form["type"] == "form"
        result = await flow.async_configure(
            form["flow_id"], {"username": "vrt@example", "password": "demo"}
        )
        assert result["type"] == "create_entry", result
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.state.value == "loaded"
        states = hass.states.async_all("cover")
        assert len(states) == 2
        assert all(s.attributes["current_position"] == 100 for s in states)
        assert [p for p, b in requests].count(LOGIN) == 1
        assert CONTROL not in [p for p, b in requests]
        entity = next(s.entity_id for s in states if "000001" in s.entity_id)
        for service, extra, frame in [
            ("set_cover_position", {"position": 80}, [101, 13, 80]),
            ("stop_cover", {}, [102, 13]),
            ("close_cover", {}, [101, 13, 0]),
            ("open_cover", {}, [101, 13, 99]),
        ]:
            await hass.services.async_call(
                "cover", service, {"entity_id": entity, **extra}, blocking=True
            )
            await hass.async_block_till_done()
            payload = [b for p, b in requests if p == CONTROL][-1]
            assert payload["deviceData"]["uid"] == "one"
            assert payload["uriData"]["cmdData"] == frame
        motors[0]["interface"]["statusData"]["state"] = 80
        await entry.runtime_data.async_refresh()
        assert hass.states.get(entity).attributes["current_position"] == 80
        options = hass.config_entries.options
        form = await options.async_init(entry.entry_id)
        assert form["type"] == "form"
        from custom_components.cherubini_ora import motor_id

        key = next(k for k, v in entry.runtime_data.data.items() if v.ids[2] == "one")
        await options.async_configure(form["flow_id"], {"inverted": [motor_id(key)]})
        await hass.async_block_till_done()
        assert hass.states.get(entity).attributes["current_position"] == 20
        await hass.services.async_call(
            "cover",
            "set_cover_position",
            {"entity_id": entity, "position": 35},
            blocking=True,
        )
        await hass.async_block_till_done()
        assert [b for p, b in requests if p == CONTROL][-1]["uriData"]["cmdData"] == [
            101,
            13,
            65,
        ]
        count = len([p for p, b in requests if p == CONTROL])
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state.value == "loaded"
        assert hass.states.get(entity).attributes["current_position"] == 20
        assert count == len([p for p, b in requests if p == CONTROL])
        form = await flow.async_init(
            DOMAIN,
            context={"source": "reauth", "entry_id": entry.entry_id},
            data=entry.data,
        )
        assert form["step_id"] == "reauth_confirm"
        result = await flow.async_configure(
            form["flow_id"], {"username": "vrt@example", "password": "changed"}
        )
        assert result["reason"] == "reauth_successful"
        await hass.async_block_till_done()
        assert entry.data["password"] == "changed"
        assert entry.state.value == "loaded"
        motors.pop()
        await entry.runtime_data.async_refresh()
        assert any(s.state == "unavailable" for s in hass.states.async_all("cover"))
        assert await hass.config_entries.async_unload(entry.entry_id)
    finally:
        await hass.async_stop(force=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("failed", [False, True])
async def test_stop_overtakes_movement(failed):
    import asyncio
    from unittest.mock import MagicMock

    from homeassistant.exceptions import HomeAssistantError

    from custom_components.cherubini_ora import OraCoordinator
    from custom_components.cherubini_ora.api import MetaError

    started = asyncio.Event()
    release = asyncio.Event()

    async def command(motor, level):
        if level is not None:
            started.set()
            await release.wait()
            if failed:
                raise MetaError()

    coordinator = OraCoordinator(MagicMock(), MagicMock(), MagicMock())
    coordinator.client.command = command
    coordinator.data = {"one": MagicMock(online=True)}
    coordinator.config_entry.async_create_background_task.side_effect = (
        lambda hass, coro, name: coro.close()
    )
    movement = asyncio.create_task(coordinator.move("one", 80))
    await asyncio.wait_for(started.wait(), 1)
    await coordinator.move("one", None)
    stopped = coordinator.pending["one"]
    assert stopped[0] is None
    release.set()
    if failed:
        with pytest.raises(HomeAssistantError):
            await movement
    else:
        await movement
    assert coordinator.pending["one"] == stopped
