"""Acceso desde otros equipos de la red local: clave, sesiones y límite de intentos.

La clave se genera sola y se guarda en ``acceso.json``. Borrar ese fichero cambia la clave y
cierra todas las sesiones. El tráfico va por HTTP: sirve para una red doméstica de confianza,
no para Internet.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import time
from pathlib import Path

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # Sin caracteres que se confundan.
SESSION_DAYS = 90
MAX_FAILURES = 8
WINDOW_S = 600
COOKIE = "inversion_sesion"


def _address(text: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        address = ipaddress.ip_address(text.split("%")[0])
    except ValueError:
        return None
    return getattr(address, "ipv4_mapped", None) or address


def host_name(header: str) -> str:
    """Nombre o IP de la cabecera Host, sin puerto."""
    header = header.strip().lower()
    return header[1:].split("]")[0] if header.startswith("[") else header.rsplit(":", 1)[0] \
        if ":" in header else header


def is_loopback(client: str | None) -> bool:
    address = _address(client or "")
    return address is not None and address.is_loopback


def is_private(client: str | None) -> bool:
    address = _address(client or "")
    return address is not None and (address.is_private or address.is_link_local)


def host_allowed(host: str, network: bool) -> bool:
    """Evita que un dominio ajeno que apunte a esta IP llegue a la aplicación."""
    if host in ("localhost", "127.0.0.1"):
        return True
    if not network:
        return False
    name = socket.gethostname().lower()
    return is_private(host) or host in (name, *(f"{name}.{s}" for s in ("local", "lan", "home")))


def lan_ip() -> str | None:
    """IP con la que este equipo sale a la red. Abrir el socket UDP no envía nada."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            ip = probe.getsockname()[0]
        except OSError:
            return None
    return ip if is_private(ip) and not is_loopback(ip) else None


class Access:
    def __init__(self, path: Path) -> None:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            groups = ["".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(4)]
            data = {"clave": "-".join(groups), "secreto": secrets.token_hex(32)}
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.chmod(path, 0o600)
        self.key: str = data["clave"]
        self._secret = bytes.fromhex(data["secreto"])
        self._failures: dict[str, list[float]] = {}

    def _sign(self, expires: str) -> str:
        message = f"{expires}|{self.key}".encode()
        return hmac.new(self._secret, message, hashlib.sha256).hexdigest()

    def new_session(self) -> str:
        expires = str(int(time.time()) + SESSION_DAYS * 86_400)
        return f"{expires}.{self._sign(expires)}"

    def valid_session(self, cookie: str | None) -> bool:
        expires, _, signature = (cookie or "").partition(".")
        return (expires.isascii() and expires.isdigit() and int(expires) > time.time()
                and hmac.compare_digest(signature.encode(), self._sign(expires).encode()))

    def blocked(self, client: str) -> bool:
        recent = [t for t in self._failures.get(client, []) if t > time.time() - WINDOW_S]
        self._failures[client] = recent
        return len(recent) >= MAX_FAILURES

    def check(self, client: str, attempt: str) -> bool:
        clean = "".join(attempt.split()).lower().replace("-", "")
        if hmac.compare_digest(clean.encode(), self.key.replace("-", "").encode()):
            self._failures.pop(client, None)
            return True
        self._failures.setdefault(client, []).append(time.time())
        return False
