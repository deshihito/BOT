"""DeepAI Code client.

Protocol (verified 2026-11-29, same as AGO BOT PR #1142/#1145):
- Base https://api.deepai.org/deepai_code, Api-Key header auth.
- X-DeepAI-Code-Theos lane probed from candidates, cached, re-probed on 426.
- X-DeepAI-Code-Instance: random per process.
- X-DeepAI-Code-Machine: sha256 hex of the machine id (raw id never sent).
- No redirect following (an invalid key gets a 302 to a login page).
- 409 session_busy: wait Retry-After (<=30s) and retry.
- Free-only: only models whose catalog theosPerRequest parses to 0 may be
  used. The guard fails closed when the catalog cannot be fetched or a
  model's price cannot be determined.

Credential sources, in order:
1. DEEPAI_API_KEY / DEEPAI_CODE_API_KEY environment variable.
2. Muse dynamic credential surrogate for `custom.deepai-code`, when the
   Muse connector helpers are importable (running inside Muse).
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://api.deepai.org/deepai_code"
HOSTS = ["api.deepai.org"]
LANE_CANDIDATES = ("4", "5", "6", "8", "12", "3", "2")
# Used only when a model's catalog entry has no parseable maxTokens.
FALLBACK_MAX_TOKENS = 16384


class DeepAIError(RuntimeError):
    pass


class NotFreeModelError(DeepAIError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise DeepAIError("redirect refused (possible invalid API key)")


def _machine_fingerprint() -> str:
    for path in ("/sys/class/dmi/id/product_uuid", "/etc/machine-id"):
        try:
            value = Path(path).read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if value:
            return hashlib.sha256("".join(value.split()).lower().encode()).hexdigest()
    return ""


def _is_free(value) -> bool:
    try:
        return float(str(value).strip()) == 0.0
    except (TypeError, ValueError):
        return False


class DeepAIClient:
    def __init__(self, api_key: str | None = None, timeout: float = 120.0):
        self._api_key = api_key or os.environ.get("DEEPAI_CODE_API_KEY") or os.environ.get("DEEPAI_API_KEY")
        self._timeout = timeout
        self._instance = secrets.token_hex(16)
        self._lane: str | None = None
        self._catalog: list[dict] | None = None
        self._surrogate_helper = None
        if not self._api_key:
            self._surrogate_helper = self._load_surrogate_helper()

    # -- credential handling -------------------------------------------------
    @staticmethod
    def _load_surrogate_helper():
        candidates = [
            "/opt/muse/skills/custom-connector-setup/bin",
            os.path.expanduser("~/workspace/custom-connectors/custom.deepai-code/bin"),
        ]
        for cand in candidates:
            if os.path.isdir(cand) and cand not in sys.path:
                sys.path.insert(0, cand)
        try:
            import dynamic_credentials  # type: ignore
            return dynamic_credentials
        except Exception:
            return None

    def _apply_auth(self, req: urllib.request.Request) -> None:
        if self._api_key:
            req.add_header("Api-Key", self._api_key)
            return
        if self._surrogate_helper is not None:
            self._surrogate_helper.add_surrogate_to_request(
                req, "custom.deepai-code", allowed_hosts=HOSTS)
            return
        raise DeepAIError(
            "no DeepAI credential: set DEEPAI_API_KEY or run inside Muse "
            "with the custom.deepai-code connector registered")

    # -- raw call ------------------------------------------------------------
    def _call(self, path: str, lane: str, payload: dict | None = None,
              timeout: float | None = None) -> tuple[int, object, dict]:
        headers = {
            "User-Agent": "AGO-HARNESS/0.1",
            "X-DeepAI-Code-Instance": self._instance,
            "X-DeepAI-Code-Theos": lane,
        }
        fp = _machine_fingerprint()
        if fp:
            headers["X-DeepAI-Code-Machine"] = fp
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            BASE + path, data=data, headers=headers,
            method="POST" if payload is not None else "GET")
        self._apply_auth(req)
        try:
            with urllib.request.build_opener(_NoRedirect()).open(
                    req, timeout=timeout or self._timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                try:
                    body = json.loads(raw)
                except json.JSONDecodeError:
                    body = {"raw": raw[:2000]}
                return resp.status, body, dict(resp.headers.items())
        except urllib.error.HTTPError as exc:
            body_raw = exc.read().decode("utf-8", errors="replace")[:1000]
            try:
                body = json.loads(body_raw)
            except json.JSONDecodeError:
                body = {"error_body": body_raw}
            return exc.code, body, dict(exc.headers.items()) if exc.headers else {}

    def _resolve_lane(self) -> str:
        if self._lane:
            return self._lane
        for cand in LANE_CANDIDATES:
            status, _body, _h = self._call("/models", cand, timeout=30)
            if status == 426:
                continue
            if status in (301, 302):
                raise DeepAIError("authentication failed (redirect from /models)")
            if status != 200:
                raise DeepAIError(f"/models probe failed: HTTP {status}")
            self._lane = cand
            return cand
        raise DeepAIError("no Theos lane candidate was accepted")

    def _request(self, path: str, payload: dict | None = None,
                 timeout: float | None = None) -> tuple[int, object]:
        lane = self._resolve_lane()
        status, body, headers = self._call(path, lane, payload, timeout)
        if status == 426:
            self._lane = None
            lane = self._resolve_lane()
            status, body, headers = self._call(path, lane, payload, timeout)
        if status == 409:  # session_busy: honour Retry-After up to 30s, retry twice
            for _ in range(2):
                wait = headers.get("Retry-After") or headers.get("retry-after") or "5"
                try:
                    wait_s = min(float(wait), 30.0)
                except ValueError:
                    wait_s = 5.0
                time.sleep(wait_s)
                status, body, headers = self._call(path, lane, payload, timeout)
                if status != 409:
                    break
        return status, body

    # -- catalog / free-only guard -------------------------------------------
    def catalog(self, refresh: bool = False) -> list[dict]:
        if self._catalog is None or refresh:
            status, body = self._request("/models")
            if status != 200 or not isinstance(body, dict):
                raise DeepAIError(f"model catalog fetch failed: HTTP {status}")
            raw = body.get("data", body.get("models", []))
            self._catalog = [m for m in raw if isinstance(m, dict)] if isinstance(raw, list) else []
        return self._catalog

    def free_models(self) -> list[dict]:
        out = []
        for m in self.catalog():
            if m.get("api") == "openai-responses":
                continue  # needs a dedicated endpoint, not chat/completions
            if _is_free(m.get("theosPerRequest")):
                out.append(m)
        return out

    def ensure_free(self, model: str) -> None:
        """Fail closed: raise unless `model` is verifiably free."""
        for m in self.catalog():
            if m.get("id") == model:
                if m.get("api") == "openai-responses":
                    raise NotFreeModelError(f"{model} is a Responses-only model, not supported")
                if _is_free(m.get("theosPerRequest")):
                    return
                raise NotFreeModelError(
                    f"{model} is a premier model (theosPerRequest={m.get('theosPerRequest')}); "
                    "AGO CODE HARNESS is free-only")
        raise NotFreeModelError(f"{model} not found in catalog; refusing (fail closed)")

    def _catalog_int(self, model: str, field: str) -> int | None:
        for m in self.catalog():
            if m.get("id") == model:
                try:
                    value = int(str(m.get(field)).strip())
                except (TypeError, ValueError):
                    return None
                return value if value > 0 else None
        return None

    def model_max_tokens(self, model: str) -> int | None:
        """The model's own output cap from the catalog (`maxTokens`)."""
        return self._catalog_int(model, "maxTokens")

    def model_context_window(self, model: str) -> int | None:
        """The model's total context window from the catalog."""
        return self._catalog_int(model, "contextWindow")

    def resolve_max_tokens(self, model: str, messages: list[dict],
                           requested: int | None) -> int:
        """Output budget for one call: the model's own maximum, shrunk so
        prompt + output fit the context window.

        Measured 2026-11-30: requesting the raw maxTokens (haiku 64000)
        against a 95000 window leaves only ~31K tokens for the prompt,
        and a real repo review died at step 17 with
        context_length_exceeded. "Nearly the model's maximum" has to
        mean the maximum that fits alongside the actual conversation.
        """
        cap = self.model_max_tokens(model)
        base = requested if requested is not None else (
            cap if cap is not None else FALLBACK_MAX_TOKENS)
        window = self.model_context_window(model)
        if window:
            try:
                est_in = len(json.dumps(messages, ensure_ascii=False)) // 3
            except (TypeError, ValueError):
                est_in = 0
            room = window - est_in - 512
            base = min(base, max(room, 1024))
        return max(1, base)

    # -- chat ------------------------------------------------------------------
    def chat(self, model: str, messages: list[dict], tools: list[dict] | None = None,
             max_tokens: int | None = None, tool_choice: str = "auto") -> dict:  # noqa: D102
        self.ensure_free(model)
        # No per-profile output cap (user decision 2026-11-30): ask for
        # (nearly) the model's own maximum so long answers and large
        # edits are never truncated by an arbitrary harness setting.
        max_tokens = self.resolve_max_tokens(model, messages, max_tokens)
        if not messages or messages[0].get("role") not in ("system", "developer"):
            messages = [{"role": "system", "content": "You are a coding assistant."}] + list(messages)
        payload: dict = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice
        status, body = self._request("/chat/completions", payload)
        if status in (301, 302):
            raise DeepAIError("authentication failed (redirect from chat endpoint)")
        if status == 403:
            raise DeepAIError(f"HTTP 403 from DeepAI Code: {json.dumps(body, ensure_ascii=False)[:300]}")
        if status != 200 or not isinstance(body, dict):
            raise DeepAIError(f"chat failed: HTTP {status}: {json.dumps(body, ensure_ascii=False)[:500]}")
        return body



class GatewayClient:
    """Chat client that talks to the Web app's model gateway.

    Used by worker processes in the Web deployment: the worker never sees
    the DeepAI key. The gateway (holding the key) validates the per-run
    token and enforces the free-only rule before calling DeepAI.
    """

    def __init__(self, base_url: str, token: str, timeout: float = 180.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._models_cache: list[dict] | None = None

    def _post(self, path: str, payload: dict) -> dict:
        req = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.token}"},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")[:500]
            raise DeepAIError(f"model gateway HTTP {exc.code}: {raw}")
        except Exception as exc:
            raise DeepAIError(f"model gateway unreachable: {type(exc).__name__}: {exc}")

    def ensure_free(self, model: str) -> None:
        body = self._post("/internal/model/check", {"model": model})
        if not body.get("free"):
            raise NotFreeModelError(body.get("error") or f"{model} is not a free model")

    def free_models(self) -> list[dict]:
        if self._models_cache is None:
            req = urllib.request.Request(
                self.base_url + "/internal/model/models",
                headers={"Authorization": f"Bearer {self.token}"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                self._models_cache = json.loads(
                    resp.read().decode("utf-8")).get("models", [])
        return self._models_cache

    def _catalog_int(self, model: str, field: str) -> int | None:
        for m in self.free_models():
            if m.get("id") == model:
                try:
                    value = int(str(m.get(field)).strip())
                except (TypeError, ValueError):
                    return None
                return value if value > 0 else None
        return None

    def model_max_tokens(self, model: str) -> int | None:
        return self._catalog_int(model, "maxTokens")

    def model_context_window(self, model: str) -> int | None:
        return self._catalog_int(model, "contextWindow")

    def chat(self, model: str, messages: list[dict], tools: list[dict] | None = None,
             max_tokens: int | None = None, tool_choice: str = "auto") -> dict:
        # max_tokens=None lets the gateway resolve the model's own maximum.
        return self._post("/internal/model/chat", {
            "model": model, "messages": messages, "tools": tools,
            "max_tokens": max_tokens, "tool_choice": tool_choice})


class FakeDeepAIClient:
    """Scripted stand-in used by tests and offline demos (AGO_HARNESS_FAKE_MODEL).

    Call 1: edit calc.py (a-b -> a+b). Call 2+: final answer. If the edit
    target does not exist the tool returns an error and the script still
    finishes on call 2, so generic projects complete too.
    """

    def __init__(self):
        self.calls = 0

    def catalog(self) -> list[dict]:
        return [{"id": "fake-1", "name": "Fake Model", "theosPerRequest": "0"}]

    def free_models(self) -> list[dict]:
        return self.catalog()

    def ensure_free(self, model: str) -> None:
        if model != "fake-1" and not model:
            raise NotFreeModelError("fake client only serves fake-1")

    def chat(self, model: str, messages: list[dict], tools: list[dict] | None = None,
             max_tokens: int | None = None, tool_choice: str = "auto") -> dict:
        self.calls += 1
        if self.calls == 1 and tools:
            msg = {"role": "assistant", "content": None,
                   "tool_calls": [{"id": "fake1", "type": "function",
                                   "function": {"name": "edit_file",
                                                "arguments": json.dumps(
                                                    {"path": "calc.py",
                                                     "old_text": "return a - b",
                                                     "new_text": "return a + b"})}}]}
            return {"choices": [{"message": msg, "finish_reason": "tool_calls"}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
        msg = {"role": "assistant", "content": "Fake run finished."}
        return {"choices": [{"message": msg, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 8, "completion_tokens": 3, "total_tokens": 11}}
