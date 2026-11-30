"""Model gateway: the only component that holds the DeepAI key.

Worker processes call it with a per-run bearer token. The gateway checks
the token, enforces the free-only rule, and forwards to DeepAI Code.
With AGO_HARNESS_FAKE_MODEL=1 it serves a scripted fake instead (tests).
"""
from __future__ import annotations

import os
import secrets
import threading

from ..deepai import DeepAIClient, DeepAIError, FakeDeepAIClient


class ModelGateway:
    def __init__(self):
        if os.environ.get("AGO_HARNESS_FAKE_MODEL"):
            self.client = FakeDeepAIClient()
        else:
            self.client = DeepAIClient()
        self._tokens: dict[str, str] = {}
        self._lock = threading.Lock()

    def register(self, job_id: str) -> str:
        token = secrets.token_urlsafe(24)
        with self._lock:
            self._tokens[token] = job_id
        return token

    def revoke(self, token: str) -> None:
        with self._lock:
            self._tokens.pop(token, None)

    def valid(self, token: str | None) -> bool:
        if not token:
            return False
        with self._lock:
            return token in self._tokens

    def job_id_for(self, token: str | None) -> str | None:
        if not token:
            return None
        with self._lock:
            return self._tokens.get(token)

    # handlers return (http_status, json_body)
    def handle_models(self, token: str | None):
        if not self.valid(token):
            return 401, {"error": "invalid run token"}
        try:
            models = [{"id": m.get("id"), "name": m.get("name"),
                       "maxTokens": m.get("maxTokens"),
                       "contextWindow": m.get("contextWindow")}
                      for m in self.client.free_models()]
            return 200, {"models": models}
        except DeepAIError as exc:
            return 502, {"error": str(exc)}

    def handle_check(self, token: str | None, payload: dict):
        if not self.valid(token):
            return 401, {"error": "invalid run token"}
        model = str(payload.get("model", ""))
        try:
            self.client.ensure_free(model)
            return 200, {"free": True}
        except DeepAIError as exc:
            return 200, {"free": False, "error": str(exc)}

    def handle_chat(self, token: str | None, payload: dict):
        if not self.valid(token):
            return 401, {"error": "invalid run token"}
        try:
            mt = payload.get("max_tokens")
            body = self.client.chat(
                str(payload.get("model", "")),
                payload.get("messages") or [],
                tools=payload.get("tools"),
                max_tokens=int(mt) if mt else None,
                tool_choice=str(payload.get("tool_choice") or "auto"))
            return 200, body
        except DeepAIError as exc:
            return 502, {"error": str(exc)}
        except Exception as exc:
            return 500, {"error": f"{type(exc).__name__}: {exc}"}
