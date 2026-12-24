from __future__ import annotations

import ipaddress
from functools import lru_cache
from typing import Union

from fastapi import Request

from app.core.config import settings

IPAddress = Union[ipaddress.IPv4Address, ipaddress.IPv6Address]
IPNetwork = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]


def _normalize_ip(raw: str) -> IPAddress | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    # Remove colchetes de IPv6 literal, ex.: [::1]
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    try:
        ip = ipaddress.ip_address(cleaned)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


@lru_cache(maxsize=64)
def parse_trusted_proxies(raw: str) -> tuple[IPNetwork, ...]:
    """Converte lista separada por vírgula de IPs/CIDRs em redes confiáveis."""
    networks: list[IPNetwork] = []
    for item in (raw or "").split(","):
        token = item.strip()
        if not token:
            continue
        try:
            net = ipaddress.ip_network(token, strict=False)
        except ValueError:
            continue
        networks.append(net)
    return tuple(networks)


def is_trusted_proxy_ip(ip: IPAddress, trusted_networks: tuple[IPNetwork, ...]) -> bool:
    return any(ip in net for net in trusted_networks)


def extract_client_ip(request: Request) -> str:
    """
    Extrai o IP real do cliente respeitando estritamente a cadeia de proxies confiáveis.

    Cadeia assumida em produção (Render + Next.js + FastAPI):
        Cliente -> Render Edge (anexa IP real à direita de X-Forwarded-For)
                -> Next.js (127.0.0.1 / proxy interno) -> FastAPI (127.0.0.1)

    Regras de segurança:
    - Se o peer TCP (`request.client.host`) NÃO estiver em `TRUSTED_PROXIES`,
      qualquer `X-Forwarded-For` é ignorado por completo.
    - Se o peer TCP ESTIVER em `TRUSTED_PROXIES`, percorre `X-Forwarded-For` da
      DIREITA para a ESQUERDA (ignora valores forjados à esquerda), pulando apenas
      IPs pertencentes a `TRUSTED_PROXIES` (e respeitando `TRUSTED_PROXY_HOPS` se > 0).
    - Qualquer entrada malformada interrompe a leitura e cai no IP do peer (fail-closed).
    """
    peer_raw = str(request.client.host).strip()[:64] if (request.client and request.client.host) else ""
    if not peer_raw:
        return "unknown"

    peer_ip = _normalize_ip(peer_raw)
    trusted_networks = parse_trusted_proxies(settings.trusted_proxies)

    # Peer não é um IP válido (ex.: "testclient") ou não é proxy confiável -> ignora X-Forwarded-For.
    if peer_ip is None or not is_trusted_proxy_ip(peer_ip, trusted_networks):
        return str(peer_ip) if peer_ip is not None else peer_raw

    forwarded_for = request.headers.get("x-forwarded-for") or ""
    if not forwarded_for.strip():
        return str(peer_ip)

    raw_parts = [part.strip() for part in forwarded_for.split(",") if part.strip()]
    if not raw_parts:
        return str(peer_ip)

    max_trusted_hops = max(0, int(settings.trusted_proxy_hops or 0))
    skipped_trusted = 0
    last_valid_ip: IPAddress = peer_ip

    for raw_part in reversed(raw_parts):
        candidate = _normalize_ip(raw_part)
        if candidate is None:
            # Fail-closed contra cabeçalho X-Forwarded-For malformado/injetado.
            return str(peer_ip)
        last_valid_ip = candidate
        if is_trusted_proxy_ip(candidate, trusted_networks):
            skipped_trusted += 1
            if max_trusted_hops > 0 and skipped_trusted >= max_trusted_hops:
                return str(candidate)
            continue
        return str(candidate)

    return str(last_valid_ip)
