"""Small asynchronous client for the Cherubini META cloud."""

import asyncio
import json
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout

HOST = "https://chcloud.it"
LOGIN = "/api/zCmd/login"
STATUS = "/api/zCmd/getCurrentNetworkStatus"
DASHBOARD = "/api/lCmd/getFullDashboard"
CONTROL = "/api/wifi/deviceControlCommand"
IDS = ("pid", "vid", "uid", "hid")


class MetaError(Exception):
    """No trustworthy response was received."""


class LoginError(MetaError):
    """Authentication was rejected."""


class Expired(MetaError):
    """An authenticated call lost its session."""


@dataclass(frozen=True)
class Motor:
    name: str
    ids: tuple[str, str, str, str]
    position: int
    online: bool

    @property
    def key(self) -> str:
        return json.dumps(self.ids, separators=(",", ":"))


def parse_dashboard(rows: object) -> dict[str, Motor]:
    """Accept only unambiguous ORA application interfaces."""
    if not isinstance(rows, list):
        raise MetaError("Unexpected dashboard format")
    motors = {}
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("deviceType") != "WIFI":
            continue
        interface = row.get("interface")
        if not isinstance(interface, dict) or interface.get("interfaceType") != "app":
            continue
        extra = row.get("additional")
        label = extra.get("epName") if isinstance(extra, dict) else None
        host = row.get("deviceHostName") or label
        if not isinstance(host, str) or not re.fullmatch(r"ORA_[0-9A-Fa-f]{6}", host):
            continue
        ids = tuple(row.get(field) for field in IDS)
        if not all(isinstance(v, str) and v.strip() for v in ids):
            continue
        identity = ids[3], ids[2]
        if identity in seen:
            raise MetaError("Ambiguous ORA device identity")
        seen.add(identity)
        status = interface.get("statusData")
        level = status.get("state") if isinstance(status, dict) else None
        if type(level) not in (int, float) or not 0 <= level <= 100:
            continue
        name = label.strip() if isinstance(label, str) and label.strip() else host
        motor = Motor(
            name,
            ids,
            100 if level == 99 else round(level),
            row.get("alive") not in (False, 4),
        )
        motors[motor.key] = motor
    return motors


def endpoint(value: str) -> str:
    """Never forward credentials to a different origin."""
    if not isinstance(value, str):
        raise MetaError("Invalid cloud address")
    try:
        parts = urlsplit(value)
    except ValueError:
        raise MetaError("Invalid cloud address") from None
    if (
        parts.scheme != "https"
        or parts.netloc not in ("chcloud.it", "chcloud.it:443")
        or parts.query
        or parts.fragment
        or ".." in parts.path
        or "//" in parts.path
        or not re.fullmatch(r"[a-zA-Z0-9_./-]*", parts.path)
    ):
        raise MetaError("Unexpected cloud address")
    return HOST + parts.path.rstrip("/")


class MetaClient:
    def __init__(self, session: ClientSession, username: str, password: str):
        self._http = session
        self._username = username
        self._password = password
        self._base = HOST
        self._token = ""
        self._lock = asyncio.Lock()

    async def _post(self, path: str, body: dict, token: str, base: str):
        headers = {
            "appId": "metaCherubini",
            "Authorization": token,
            "Accept": "application/json, text/plain, */*",
        }
        try:
            async with self._http.post(
                base + path,
                json=body,
                headers=headers,
                allow_redirects=False,
                timeout=ClientTimeout(total=27 if path == LOGIN else 20),
            ) as response:
                if response.status in (401, 403) or (
                    path == DASHBOARD and response.status == 404
                ):
                    if path == LOGIN:
                        raise LoginError("META rejected sign-in")
                    raise Expired("Session rejected")
                if not 200 <= response.status < 300:
                    raise MetaError(f"META returned HTTP {response.status}")
                raw = await response.read()
        except (ClientError, TimeoutError) as err:
            raise MetaError("Cannot reach META") from err
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            if path == CONTROL and raw.strip().lower() in (b"", b"ok"):
                return None
            raise MetaError("Invalid META response") from None
        if data is False:
            raise MetaError("META rejected the request")
        if isinstance(data, dict) and (
            data.get("error") or data.get("success") is False
        ):
            if path == LOGIN:
                raise LoginError("Sign-in rejected")
            raise MetaError("META rejected the request")
        return data

    async def _session(self) -> str:
        async with self._lock:
            if self._token:
                return self._token
            data = await self._post(
                LOGIN,
                {
                    "uriAPI": "/register/login",
                    "uriData": {
                        "usrname": self._username,
                        "passwd": self._password,
                        "email": "",
                    },
                },
                "",
                HOST,
            )
            if not isinstance(data, dict):
                raise MetaError("Invalid login response")
            token = data.get("widToken")
            if (
                not data.get("userId")
                or not isinstance(token, str)
                or not token.strip()
            ):
                raise LoginError("No valid session")
            if not token.isascii() or not token.isprintable():
                raise MetaError("Invalid session token")
            base = endpoint(data.get("CloudServerURL") or HOST)
            try:
                status = await self._post(STATUS, {}, token, base)
            except Expired:
                raise LoginError("New session rejected") from None
            if not status:
                raise MetaError("Network status unavailable")
            self._base, self._token = base, token
            return token

    async def dashboard(self) -> dict[str, Motor]:
        for attempt in range(2):
            token = await self._session()
            try:
                data = await self._post(DASHBOARD, {"a": 0}, token, self._base)
                return parse_dashboard(data)
            except Expired:
                if self._token == token:
                    self._token = ""
                if attempt:
                    raise LoginError("Session rejected after sign-in") from None
        raise LoginError("Session rejected")

    async def command(self, motor: Motor, level: int | None):
        """None means stop. Never retry a movement, even after a timeout."""
        if level is not None and (type(level) is not int or not 0 <= level <= 100):
            raise ValueError("Invalid position")
        frame = [102, 13] if level is None else [101, 13, min(level, 99)]
        token = await self._session()
        try:
            await self._post(
                CONTROL,
                {
                    "cmdName": "zrxSerial",
                    "deviceData": dict(zip(IDS, motor.ids, strict=True)),
                    "uriData": {"cmdData": frame},
                },
                token,
                self._base,
            )
        except Expired:
            if self._token == token:
                self._token = ""
            raise
