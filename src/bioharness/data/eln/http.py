"""A small read-only HTTP client for ELN/LIMS REST APIs.

Only GET requests go out, plus POSTs to endpoints a connector names explicitly as queries (openBIS's
JSON-RPC search methods). Anything else raises before a byte leaves the machine, so a connector can't
write to a notebook by mistake. Errors never include query strings or headers, which carry keys.

Tests and demos swap the network for :class:`MockTransport`, which hands each request to a Python
function that plays the vendor's API.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable


class ElnApiError(RuntimeError):
    pass


class ReadOnlyViolation(ElnApiError):
    pass


@dataclass
class Response:
    status: int
    body: bytes
    headers: dict = field(default_factory=dict)

    def json(self) -> Any:
        try:
            return json.loads(self.body.decode("utf-8") or "null")
        except ValueError as e:
            raise ElnApiError(f"expected JSON, got: {self.text()[:200]!r}") from e

    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


class Transport:
    def send(self, method: str, url: str, headers: dict, body: bytes | None, timeout: float) -> Response:  # pragma: no cover
        raise NotImplementedError


class UrllibTransport(Transport):
    """The real network, through the standard library (honours HTTPS_PROXY and system CAs)."""

    def send(self, method, url, headers, body, timeout):
        req = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return Response(r.status, r.read(), dict(r.headers))
        except urllib.error.HTTPError as e:
            return Response(e.code, e.read() or b"", dict(e.headers or {}))


#: a mock API: (method, path, query, headers, json body) -> (status, payload). A str/bytes payload is sent
#: as-is (XML APIs); anything else is JSON-encoded.
MockHandler = Callable[[str, str, dict, dict, Any], tuple[int, Any]]


class MockTransport(Transport):
    def __init__(self, handler: MockHandler):
        self.handler = handler
        self.calls: list[tuple[str, str]] = []

    def send(self, method, url, headers, body, timeout):
        u = urllib.parse.urlsplit(url)
        query = {k: v[-1] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}
        payload = json.loads(body) if body else None
        self.calls.append((method, u.path))
        status, out = self.handler(method, u.path, query, {k.lower(): v for k, v in headers.items()}, payload)
        if isinstance(out, str):
            out = out.encode()
        elif not isinstance(out, bytes):
            out = json.dumps(out).encode()
        return Response(status, out)


def _redact(url: str) -> str:
    """URL without its query string (which may hold tokens or signatures)."""
    u = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, "", ""))


class ReadOnlyClient:
    def __init__(self, base_url: str, transport: Transport | None = None, headers: dict | None = None,
                 params: dict | None = None, allow_post: tuple[str, ...] = (), timeout: float = 60.0,
                 retries: int = 3, throttle_s: float = 0.0, sleep: Callable[[float], None] = time.sleep):
        self.base_url = base_url.rstrip("/")
        self.transport = transport or UrllibTransport()
        self.headers = {"Accept": "application/json", "User-Agent": "bioharness", **(headers or {})}
        self.params = dict(params or {})
        self.allow_post = allow_post
        self.timeout = timeout
        self.retries = retries
        self.throttle_s = throttle_s
        self.sleep = sleep
        self.requests = 0
        self._last = 0.0

    def url(self, path: str, params: dict | None = None) -> str:
        if path.startswith(("http://", "https://")):
            url = path
        else:
            url = self.base_url + "/" + path.lstrip("/")
        q = {**self.params, **(params or {})}
        q = {k: ("true" if v is True else "false" if v is False else v) for k, v in q.items() if v is not None}
        if q:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(q)
        return url

    def _send(self, method: str, url: str, body: bytes | None, headers: dict | None = None) -> Response:
        h = dict(self.headers)
        if body is not None:
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        for attempt in range(self.retries + 1):
            if self.throttle_s:
                wait = self._last + self.throttle_s - time.monotonic()
                if wait > 0:
                    self.sleep(wait)
            try:
                r = self.transport.send(method, url, h, body, self.timeout)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if attempt == self.retries:
                    raise ElnApiError(f"could not reach {_redact(url)}: {e}") from None
                self.sleep(2 ** attempt)
                continue
            finally:
                self._last = time.monotonic()
                self.requests += 1
            if r.status in (429, 502, 503, 504) and attempt < self.retries:
                self.sleep(2 ** attempt)
                continue
            if r.status in (401, 403):
                raise ElnApiError(f"{r.status} from {_redact(url)}: check the API key/token and its permissions")
            if r.status >= 400:
                raise ElnApiError(f"{r.status} from {_redact(url)}: {r.text()[:300]}")
            return r
        raise ElnApiError(f"gave up on {_redact(url)}")  # pragma: no cover

    def get(self, path: str, params: dict | None = None, headers: dict | None = None) -> Response:
        return self._send("GET", self.url(path, params), None, headers)

    def get_json(self, path: str, params: dict | None = None) -> Any:
        return self.get(path, params).json()

    def post_query(self, path: str, payload: Any, method_name: str | None = None) -> Any:
        """POST a read query. Only for endpoints/methods the connector allowed up front."""
        key = method_name or path
        if key not in self.allow_post:
            raise ReadOnlyViolation(f"refusing to POST {key!r}: bio-harness connectors are read-only")
        return self._send("POST", self.url(path), json.dumps(payload).encode()).json()

    def __getattr__(self, name):  # put/patch/delete simply don't exist
        if name in {"put", "patch", "delete", "post"}:
            raise ReadOnlyViolation(f"{name.upper()} is not available: bio-harness connectors are read-only")
        raise AttributeError(name)
