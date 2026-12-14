import json
import threading
from typing import Any

import redis

from bot import config

_lock = threading.RLock()
_client: redis.Redis | None = None

_CERT_FIELDS = ("user_id", "p12_path", "prov_path", "password", "name", "cert_id")


def _get_client() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(
            config.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
            health_check_interval=30,
        )
    return _client


def _lang_key(user_id: int) -> str:
    return f"ipawind:lang:{int(user_id)}"


def _certs_key(user_id: int) -> str:
    return f"ipawind:certs:{int(user_id)}"


def _order_key(user_id: int) -> str:
    return f"ipawind:certs:{int(user_id)}:order"


def _decode_cert(raw: str | None) -> dict[str, Any] | None:
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return {k: data.get(k) for k in _CERT_FIELDS}


def init_db() -> None:
    """Verify Redis connectivity. Schema is created lazily by the bot."""
    with _lock:
        _get_client().ping()


def get_lang(user_id: int) -> str | None:
    with _lock:
        value = _get_client().get(_lang_key(user_id))
        return value or None


def set_lang(user_id: int, lang: str) -> None:
    with _lock:
        _get_client().set(_lang_key(user_id), str(lang))


def list_certs(user_id: int) -> list[dict[str, Any]]:
    with _lock:
        client = _get_client()
        certs_key = _certs_key(user_id)
        order_key = _order_key(user_id)
        ids = client.lrange(order_key, 0, -1)
        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        for cert_id in ids:
            if cert_id in seen:
                continue
            seen.add(cert_id)
            raw = client.hget(certs_key, cert_id)
            cert = _decode_cert(raw)
            if cert is not None:
                result.append(cert)
        if result:
            return result
        # Fallback for data written without the order list (e.g. restored dump).
        for cert_id, raw in client.hgetall(certs_key).items():
            cert = _decode_cert(raw)
            if cert is not None:
                result.append(cert)
        return result


def get_cert(user_id: int, cert_id: str) -> dict[str, Any] | None:
    with _lock:
        raw = _get_client().hget(_certs_key(user_id), str(cert_id))
        return _decode_cert(raw)


def add_cert(
    user_id: int,
    p12_path: str,
    prov_path: str,
    password: str | None,
    name: str,
    cert_id: str,
) -> None:
    cert = {
        "user_id": int(user_id),
        "p12_path": str(p12_path),
        "prov_path": str(prov_path),
        "password": password,
        "name": str(name),
        "cert_id": str(cert_id),
    }
    payload = json.dumps(cert, ensure_ascii=False)
    with _lock:
        client = _get_client()
        certs_key = _certs_key(user_id)
        order_key = _order_key(user_id)
        existed = bool(client.hexists(certs_key, str(cert_id)))
        client.hset(certs_key, str(cert_id), payload)
        if not existed:
            client.rpush(order_key, str(cert_id))


def delete_cert(user_id: int, cert_id: str) -> bool:
    with _lock:
        client = _get_client()
        certs_key = _certs_key(user_id)
        order_key = _order_key(user_id)
        removed = int(client.hdel(certs_key, str(cert_id)))
        client.lrem(order_key, 0, str(cert_id))
        return removed > 0
