"""Local LLM configuration and health check using Ollama via LangChain."""

import json
import re
import urllib.error
import urllib.request
from typing import Any, Type, TypeVar

from langchain_ollama import ChatOllama
from pydantic import BaseModel, ValidationError

from src.config import get_config

T = TypeVar("T", bound=BaseModel)


class LocalLLMError(Exception):
    """Raised when the local Ollama LLM is unreachable or returns invalid output."""


def check_ollama_health() -> tuple[bool, str, list[str]]:
    """Check if Ollama server is reachable and list available local models.

    Returns (is_healthy, status_message, available_models).
    """
    cfg = get_config()
    url = f"{cfg.ollama_base_url.rstrip('/')}/api/tags"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            if not models:
                return (
                    True,
                    f"Ollama is running at {cfg.ollama_base_url}, but no models are pulled yet. "
                    f"Run: ollama pull {cfg.ollama_model}",
                    [],
                )
            has_configured = any(
                m == cfg.ollama_model or m.startswith(f"{cfg.ollama_model}:")
                for m in models
            )
            if has_configured:
                return True, f"Ollama ready with model '{cfg.ollama_model}'.", models
            return (
                True,
                f"Ollama running, but configured model '{cfg.ollama_model}' is not pulled. "
                f"Available: {', '.join(models[:5])}",
                models,
            )
    except urllib.error.URLError:
        return (
            False,
            f"Ollama is not reachable at {cfg.ollama_base_url}. Start Ollama locally first.",
            [],
        )
    except Exception as exc:
        return False, f"Error checking Ollama status: {exc}", []


def get_local_llm(json_mode: bool = False) -> ChatOllama:
    """Create a configured ChatOllama instance."""
    cfg = get_config()
    kwargs: dict[str, Any] = {
        "model": cfg.ollama_model,
        "base_url": cfg.ollama_base_url,
        "temperature": cfg.ollama_temperature,
        "client_kwargs": {"timeout": cfg.ollama_timeout},
    }
    if json_mode:
        kwargs["format"] = "json"
    return ChatOllama(**kwargs)


def parse_structured_json(raw_text: str, schema: Type[T]) -> T:
    """Parse and validate JSON from LLM output into a Pydantic model, with cleanup fallback."""
    cleaned = raw_text.strip()
    # Strip markdown code fences if the model included them
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)

    try:
        payload = json.loads(cleaned)
        return schema.model_validate(payload)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise LocalLLMError(f"Invalid AI JSON response: {exc}") from exc
