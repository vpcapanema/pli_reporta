"""Geração e verificação do nonce de captura in-app.

Uso: o cliente pede um nonce ao backend imediatamente antes de abrir a câmera.
O nonce é assinado com SECRET_KEY e tem TTL curto. No envio do reporte, o cliente
devolve o nonce; o backend confirma assinatura e validade. Isso eleva s_capture_inapp.
"""
from __future__ import annotations

import time

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from ..config import settings


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt="pli-reporta-capture")


def issue_nonce(client_id: str | None = None) -> str:
    payload = {"client_id": client_id or "anon"}
    return _serializer().dumps(payload)


# Nonces ja consumidos (uso unico): nonce -> timestamp de consumo.
# Processo roda com um unico worker uvicorn (Dockerfile), por isso um
# dict em memoria e suficiente sem precisar de armazenamento compartilhado.
_used_nonces: dict[str, float] = {}


def _purge_expired_used_nonces(now: float) -> None:
    ttl = settings.capture_nonce_offline_ttl_seconds
    expired = [n for n, ts in _used_nonces.items() if now - ts > ttl]
    for n in expired:
        _used_nonces.pop(n, None)


def verify_nonce(nonce: str | None, *, offline: bool = False) -> bool:
    if not nonce:
        return False
    max_age = (
        settings.capture_nonce_offline_ttl_seconds
        if offline
        else settings.capture_nonce_ttl_seconds
    )
    try:
        _serializer().loads(nonce, max_age=max_age)
    except (SignatureExpired, BadSignature):
        return False

    now = time.time()
    _purge_expired_used_nonces(now)
    if nonce in _used_nonces:
        return False
    _used_nonces[nonce] = now
    return True
