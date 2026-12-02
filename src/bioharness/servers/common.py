from __future__ import annotations

import json
import os
import time
from functools import cached_property
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from .. import audit as _audit
from ..config import ConfigError, HarnessConfig, load_config
from ..provenance.store import ProvenanceStore

TRUST_HEADER_ENV = "BIOHARNESS_TRUST_USER_HEADER"


class App:
    """Lazily loaded project state shared by a server's tools."""

    def __init__(self, config_path: str | Path | None = None):
        self.config_path = config_path or os.environ.get("BIOHARNESS_CONFIG")

    @cached_property
    def config(self) -> HarnessConfig:
        return load_config(self.config_path)

    @cached_property
    def engine(self):
        from ..data.engine import DataEngine

        return DataEngine(self.config)

    @cached_property
    def store(self) -> ProvenanceStore:
        return ProvenanceStore(self.config.runs_dir)

    @cached_property
    def audit(self) -> _audit.AuditLog | None:
        try:
            cfg = self.config
        except ConfigError:
            return None  # the tool call itself will report the broken config
        return _audit.AuditLog(cfg.audit_dir, enabled=cfg.audit)


def _client_name(context: Any) -> str | None:
    try:
        info = context.request_context.session.client_params.client_info
        return f"{info.name} {info.version}".strip()
    except Exception:
        return None


def _result_text(res: Any) -> tuple[str, bool, int]:
    content = getattr(res, "content", None) or []
    texts = [getattr(c, "text", "") for c in content if getattr(c, "type", None) == "text"]
    text = "\n".join(texts)
    return text, bool(getattr(res, "is_error", False)), len(text)


class AuditedServer(MCPServer):
    """An MCP server whose every tool call is written to the project's audit log."""

    def __init__(self, app: App, name: str, **kw: Any):
        super().__init__(name, **kw)
        self._app = app

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None):
        log = self._app.audit
        if log is None or not log.enabled:
            return await super().call_tool(name, arguments, context)
        user, source = _audit.local_user()
        client = _client_name(context) if context is not None else None
        try:
            hdr = _audit.user_from_headers(context.headers) if context is not None else None
        except Exception:
            hdr = None
        if hdr:
            if os.environ.get(TRUST_HEADER_ENV, "").lower() in ("1", "true", "yes"):
                user, source = hdr
            else:  # a client can put anything in a header; only a trusted front end may name the user
                client = f"{client or 'client'}; claimed user {hdr[0]}"
        t0 = time.perf_counter()
        with _audit.scope(user, source) as sc:
            try:
                res = await super().call_tool(name, arguments, context)
            except BaseException as e:
                log.record(server=self.name, tool=name, args=arguments, outcome="error",
                           error=f"{type(e).__name__}: {e}"[:1000], duration_ms=(time.perf_counter() - t0) * 1000,
                           run_ids=sc.run_ids, user=user, user_source=source, client=client)
                _audit.flush_events(log, sc, "eln", user, source, client)
                raise
            text, is_error, n = _result_text(res)
            outcome, err = _audit.outcome_of(text, is_error)
            log.record(server=self.name, tool=name, args=arguments, outcome=outcome, error=err,
                       duration_ms=(time.perf_counter() - t0) * 1000, run_ids=sc.run_ids, user=user,
                       user_source=source, result_chars=n, client=client)
            _audit.flush_events(log, sc, "eln", user, source, client)
            return res


def dumps(obj: Any) -> str:
    return json.dumps(obj, indent=1, default=str)


def error_text(e: Exception) -> str:
    return f"Error: {e}"
