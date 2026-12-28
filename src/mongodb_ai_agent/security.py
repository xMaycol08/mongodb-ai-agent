"""Protección del servidor local frente a páginas web externas abiertas en el mismo navegador."""

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_BODY_BYTES = 16_384  # Una pregunta de 2000 caracteres ocupa mucho menos.

RESPONSE_HEADERS = {
    # Sin recursos remotos: una respuesta del modelo no puede enviar datos fuera cargando una imagen.
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def rejection(method: str, headers: Headers) -> tuple[int, str] | None:
    """Motivo para no atender una petición a la API, o None si es válida."""
    origin = headers.get("origin")
    if origin is not None and origin != f"http://{headers.get('host')}":
        return 403, "foreign_origin"
    if headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return 403, "foreign_origin"
    if method == "POST":
        length = headers.get("content-length", "")
        if "transfer-encoding" in headers or (length and not length.isdigit()):
            return 411, "length_required"
        if int(length or 0) > MAX_BODY_BYTES:
            return 413, "too_large"
    return None


class LocalOnlyMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(RESPONSE_HEADERS)
            await send(message)

        rejected = rejection(scope["method"], Headers(scope=scope)) if scope["path"].startswith("/api") else None
        if rejected:
            await JSONResponse({"detail": rejected[1]}, rejected[0])(scope, receive, send_with_headers)
        else:
            await self.app(scope, receive, send_with_headers)
