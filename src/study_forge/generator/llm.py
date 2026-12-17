from __future__ import annotations

import logging
import ollama

from study_forge.config import Settings, get_settings


logger = logging.getLogger(__name__)


class LLMClientError(RuntimeError):
    """Raised when communicating with the local Ollama server fails."""


def build_client(settings: Settings | None = None) -> ollama.Client:
    cfg = settings or get_settings()
    return ollama.Client(host=cfg.ollama_host)


def list_local_models(settings: Settings | None = None) -> list[str]:
    cfg = settings or get_settings()
    client = build_client(cfg)
    response = client.list()
    models = getattr(response, "models", None) or []
    names = [getattr(m, "model", "") or getattr(m, "name", "") for m in models]
    return sorted({n.strip() for n in names if n and n.strip()})


def check_ollama_health(settings: Settings | None = None) -> tuple[bool, str]:
    cfg = settings or get_settings()
    try:
        names = list_local_models(cfg)
        if names:
            return True, f"Connected to Ollama at {cfg.ollama_host} ({len(names)} model(s) available)"
        return True, f"Connected to Ollama at {cfg.ollama_host} (no local models listed yet)"
    except Exception as exc:
        return False, f"Ollama unreachable at {cfg.ollama_host}: {exc}"


def generate_text(
    prompt: str,
    *,
    system_prompt: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
    settings: Settings | None = None,
) -> str:
    clean_prompt = prompt.strip()
    if not clean_prompt:
        raise ValueError("Prompt must not be empty.")

    cfg = settings or get_settings()
    target_model = (model or cfg.model_name).strip()
    target_temp = cfg.temperature if temperature is None else float(temperature)

    messages: list[dict[str, str]] = []
    if system_prompt and system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()})
    messages.append({"role": "user", "content": clean_prompt})

    try:
        client = build_client(cfg)
        response = client.chat(
            model=target_model,
            messages=messages,
            options={"temperature": target_temp},
        )
    except Exception as exc:
        raise LLMClientError(f"Ollama chat failed for model '{target_model}': {exc}") from exc

    content = getattr(getattr(response, "message", None), "content", "") or ""
    result = content.strip()
    if not result:
        raise LLMClientError(f"Ollama returned an empty response for model '{target_model}'.")
    return result
