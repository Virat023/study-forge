from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class OllamaCallResult:
    ok: bool
    content: str
    error_kind: str | None = None
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "content": self.content,
            "error_kind": self.error_kind,
            "error_message": self.error_message,
        }


def classify_ollama_exception(exc: Exception) -> tuple[str, str]:
    """Map Ollama/network/timeout exceptions into stable diagnostic categories."""
    if isinstance(exc, TimeoutError):
        return ("timeout", f"Local Ollama request timed out: {exc}")
    if isinstance(exc, ConnectionError):
        return ("connection_error", f"Unable to reach local Ollama daemon: {exc}")

    msg = str(exc).strip() or exc.__class__.__name__
    lowered = msg.lower()
    if "timeout" in lowered or "timed out" in lowered:
        return ("timeout", f"Local Ollama request timed out: {msg}")
    if "connection" in lowered or "refused" in lowered or "unreachable" in lowered:
        return ("connection_error", f"Unable to reach local Ollama daemon: {msg}")
    return ("runtime_error", f"Local Ollama call failed: {msg}")


def call_ollama_with_fallback(
    call_fn: Callable[[], str],
    *,
    fallback_content: str = "Local Ollama is currently unavailable. Retry or review saved notes.",
) -> OllamaCallResult:
    """Execute an Ollama call and return a structured fallback result on failure."""
    try:
        output = call_fn()
    except Exception as exc:  # noqa: BLE001 - intentional boundary guard for offline/local runtime
        kind, message = classify_ollama_exception(exc)
        return OllamaCallResult(
            ok=False,
            content=fallback_content,
            error_kind=kind,
            error_message=message,
        )

    text = "" if output is None else str(output)
    if not text.strip():
        return OllamaCallResult(
            ok=False,
            content=fallback_content,
            error_kind="empty_response",
            error_message="Local Ollama returned an empty response.",
        )
    return OllamaCallResult(ok=True, content=text)
