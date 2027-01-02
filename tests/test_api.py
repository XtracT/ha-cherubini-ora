"""Cloud protocol tests with in-memory HTTP responses."""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.cherubini_ora.api import (
    CONTROL,
    DASHBOARD,
    HOST,
    LOGIN,
    STATUS,
    LoginError,
    MetaClient,
    MetaError,
    endpoint,
    parse_dashboard,
)


def row():
    return {
        "uid": "motor",
        "hid": "house",
        "pid": "product",
        "vid": "vendor",
        "deviceHostName": "ORA_ABC123",
        "deviceType": "WIFI",
        "additional": {"epName": "Terrace"},
        "interface": {"interfaceType": "app", "statusData": {"state": 99}},
    }


def client(*responses):
    session = MagicMock()

    def response(status, data):
        context = MagicMock()
        value = context.__aenter__.return_value
        value.status = status
        value.read = AsyncMock(return_value=json.dumps(data).encode())
        return context

    session.post.side_effect = [response(*args) for args in responses]
    return MetaClient(session, "vrt@example", "test"), session.post


def login(token):
    return [
        (
            200,
            {"userId": "user", "widToken": token, "localServerURL": "https://0.0.0.0"},
        ),
        (200, {"status": "ok"}),
    ]


@pytest.mark.asyncio
async def test_session():
    api, post = client(
        *login("a"), (200, [row()]), (401, None), *login("b"), (200, [row()]), (200, {})
    )
    await api.dashboard()
    motor = next(iter((await api.dashboard()).values()))
    await api.command(motor, 100)
    calls = post.call_args_list
    assert [c.args[0] for c in calls] == [
        HOST + p
        for p in (
            LOGIN,
            STATUS,
            DASHBOARD,
            DASHBOARD,
            LOGIN,
            STATUS,
            DASHBOARD,
            CONTROL,
        )
    ]
    assert calls[0].kwargs["json"] == {
        "uriAPI": "/register/login",
        "uriData": {"usrname": "vrt@example", "passwd": "test", "email": ""},
    }
    assert [c.kwargs["headers"]["Authorization"] for c in calls] == [
        "",
        "a",
        "a",
        "a",
        "",
        "b",
        "b",
        "b",
    ]
    assert all(c.kwargs["allow_redirects"] is False for c in calls)
    assert calls[-1].kwargs["json"] == {
        "cmdName": "zrxSerial",
        "deviceData": {
            "pid": "product",
            "vid": "vendor",
            "hid": "house",
            "uid": "motor",
        },
        "uriData": {"cmdData": [101, 13, 99]},
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [401, 403, 500, 302])
async def test_command_never_replayed(status):
    api, post = client(*login("a"), (200, [row()]), (status, None))
    motor = next(iter((await api.dashboard()).values()))
    with pytest.raises(MetaError):
        await api.command(motor, 80)
    assert post.call_count == 4


@pytest.mark.asyncio
async def test_reauthentication_bounded():
    api, post = client(*login("a"), (401, None), *login("b"), (401, None))
    with pytest.raises(LoginError):
        await api.dashboard()
    assert post.call_count == 6


def test_parse():
    other = row()
    other["deviceHostName"] = "OTHER"
    control = row()
    control["interface"]["interfaceType"] = "mgm"
    (motor,) = parse_dashboard([row(), other, control]).values()
    assert motor.position == 100
    assert motor.name == "Terrace"
    with pytest.raises(MetaError):
        parse_dashboard([row(), row()])
    for value in (True, None, "99", -1, 150):
        bad = row()
        bad["interface"]["statusData"]["state"] = value
        assert not parse_dashboard([bad])


@pytest.mark.parametrize(
    "url",
    [
        "http://chcloud.it",
        "https://chcloud.it.evil.example",
        "https://user@chcloud.it",
        "https://0.0.0.0",
        "https://chcloud.it/../",
        "https://chcloud.it?token=x",
    ],
)
def test_origin(url):
    with pytest.raises(MetaError):
        endpoint(url)


@pytest.mark.asyncio
async def test_invalid_token_never_sent():
    api, post = client(*login("token\r\nInjected: value"))
    with pytest.raises(MetaError, match="Invalid session token"):
        await api.dashboard()
    assert post.call_count == 1


@pytest.mark.asyncio
async def test_negative_command_response():
    api, post = client(*login("a"), (200, [row()]), (200, False))
    motor = next(iter((await api.dashboard()).values()))
    with pytest.raises(MetaError):
        await api.command(motor, 80)
    assert post.call_count == 4
