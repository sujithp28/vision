"""HTTP security baseline for VisionForge's local API (migration step M3).

The API runs on the user's own machine, so the main attacker is not someone
on the internet but **a web page open in the user's browser**. A page can
send requests to http://127.0.0.1:8000. This middleware stops it:

* **Host check** (in ``TrustedHostMiddleware``, configured by the app):
  defeats DNS rebinding, where evil.example resolves to 127.0.0.1.
* **Origin check**: browsers attach ``Origin`` to cross-site POSTs. A
  state-changing request whose Origin is not an allowed origin is refused,
  so a page cannot make the API run (possibly paid) model calls or, later,
  file changes. Requests without Origin (curl, scripts) are not browser
  CSRF and pass.
* **Bearer token** on ``/api/``, the docs and the OpenAPI schema when one
  is configured (mandatory when listening on a non-loopback address).
  Compared in constant time.
* **Security headers** and a Content-Security-Policy that only allows
  scripts from this server.
"""

from __future__ import annotations

import hmac
import json
from collections.abc import Iterable

from starlette.types import ASGIApp, Message, Receive, Scope, Send

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
PROTECTED_PREFIXES = ("/api/", "/docs", "/redoc")

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    # The legacy planner page uses a <style> block and style attributes.
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)
SECURITY_HEADERS = (
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
    (b"content-security-policy", CONTENT_SECURITY_POLICY.encode()),
)


def _header(scope: Scope, name: bytes) -> str | None:
    for key, value in scope.get("headers", ()):
        if key == name:
            return str(value.decode("latin-1"))
    return None


def _is_protected(path: str) -> bool:
    return path.startswith(PROTECTED_PREFIXES) or path.endswith("/openapi.json")


class SecurityMiddleware:
    """Origin check, optional bearer-token auth and security headers (ASGI)."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        allowed_origins: Iterable[str],
        auth_token: str | None = None,
    ) -> None:
        self.app = app
        self.allowed_origins = frozenset(o.rstrip("/") for o in allowed_origins)
        self._token = auth_token.encode() if auth_token else None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope["method"]
        path = scope["path"]

        origin = _header(scope, b"origin")
        if (
            method in UNSAFE_METHODS
            and origin is not None
            and origin.rstrip("/") not in self.allowed_origins
        ):
            await self._reject(send, 403, "Forbidden", "Request origin is not allowed")
            return

        if self._token is not None and _is_protected(path) and not self._authorized(scope):
            await self._reject(send, 401, "Unauthorized", "A valid access token is required")
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {key.lower() for key, _ in headers}
                headers.extend(h for h in SECURITY_HEADERS if h[0] not in present)
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)

    def _authorized(self, scope: Scope) -> bool:
        assert self._token is not None
        value = _header(scope, b"authorization") or ""
        scheme, _, supplied = value.partition(" ")
        if scheme.lower() != "bearer" or not supplied:
            return False
        return hmac.compare_digest(supplied.strip().encode(), self._token)

    @staticmethod
    async def _reject(send: Send, status: int, error: str, message: str) -> None:
        body = json.dumps({"error": error, "message": message, "status_code": status}).encode()
        headers = [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode()),
            *SECURITY_HEADERS,
        ]
        if status == 401:
            headers.append((b"www-authenticate", b"Bearer"))
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})


__all__ = ["CONTENT_SECURITY_POLICY", "SecurityMiddleware"]
