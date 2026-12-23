from __future__ import annotations

import re
from typing import Any

from weasyprint.urls import URLFetcher

_ALLOWED_DATA_IMAGE_RE = re.compile(
    r"^data:image/(?:png|jpeg|jpg|webp|svg\+xml);base64,[A-Za-z0-9+/=\s]+$",
    re.IGNORECASE,
)


class SafeWeasyPrintURLFetcher(URLFetcher):
    """
    Bloqueia SSRF e leitura de arquivos locais pelo WeasyPrint:
    permite apenas protocolo `data:` com imagens base64 já validadas pelo backend.
    """

    def __init__(self) -> None:
        super().__init__(
            timeout=5,
            allowed_protocols=("data",),
            allow_redirects=False,
        )

    def fetch(self, url: str, headers: dict[str, str] | None = None) -> Any:
        cleaned = (url or "").strip()
        if _ALLOWED_DATA_IMAGE_RE.match(cleaned):
            return super().fetch(cleaned, headers=headers)
        raise ValueError(f"URL externa ou não autorizada bloqueada no renderizador de PDF: {cleaned[:64]}")


safe_weasyprint_url_fetcher = SafeWeasyPrintURLFetcher()
