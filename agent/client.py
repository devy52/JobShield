"""
Module: agent.client
Purpose: Multi-provider OpenAI-compatible LLM client factory supporting OpenRouter
free models, NVIDIA Build (NIM), Fireworks AI, and custom OpenAI endpoints, plus
shared resilient JSON-object parsing for varied model responses.
Inputs: Environment variables (LLM_PROVIDER, OPENROUTER_API_KEY, NVIDIA_API_KEY,
FIREWORKS_API_KEY, LLM_BASE_URL, LLM_API_KEY, LLM_*_MODEL / FIREWORKS_*_MODEL).
Outputs: Configured OpenAI client instances, active provider summaries, and parsed dicts.
Architecture fit: Shared inference configuration boundary for extraction, orchestrator,
synthesis, and FastAPI health reporting (ADR-006).
"""

import json
import os
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

FIREWORKS_BASE_URL = "https://api.fireworks.ai/inference/v1"
DEFAULT_LLM_TIMEOUT_SECONDS = 45.0

PROVIDER_PRESETS: Dict[str, Dict[str, Any]] = {
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_env": "OPENROUTER_API_KEY",
        "default_models": {
            "extraction": "openrouter/free",
            "orchestrator": "openrouter/free",
            "synthesis": "openrouter/free",
        },
    },
    "nvidia": {
        "base_url": "https://integrate.api.nvidia.com/v1",
        "key_env": "NVIDIA_API_KEY",
        "default_models": {
            "extraction": "nvidia/nemotron-3-ultra-550b-a55b",
            "orchestrator": "nvidia/nemotron-3-ultra-550b-a55b",
            "synthesis": "nvidia/nemotron-3-ultra-550b-a55b",
        },
    },
    "fireworks": {
        "base_url": FIREWORKS_BASE_URL,
        "key_env": "FIREWORKS_API_KEY",
        "default_models": {
            "extraction": "accounts/fireworks/models/deepseek-v4p1-flash",
            "orchestrator": "accounts/fireworks/models/deepseek-v4p1-flash",
            "synthesis": "accounts/fireworks/models/deepseek-v4p1-flash",
        },
    },
}


def detect_provider() -> str:
    """
    Determine which LLM provider preset is active.
    Priority: explicit LLM_PROVIDER -> LLM_BASE_URL+LLM_API_KEY ('custom') ->
    OPENROUTER_API_KEY -> NVIDIA_API_KEY -> FIREWORKS_API_KEY -> 'openrouter'.
    """
    explicit = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if explicit in ("openrouter", "nvidia", "fireworks", "custom"):
        return explicit

    if os.environ.get("LLM_BASE_URL") and os.environ.get("LLM_API_KEY"):
        return "custom"
    if os.environ.get("OPENROUTER_API_KEY"):
        return "openrouter"
    if os.environ.get("NVIDIA_API_KEY"):
        return "nvidia"
    if os.environ.get("FIREWORKS_API_KEY"):
        return "fireworks"
    return "openrouter"


def resolve_llm_config() -> Dict[str, Any]:
    """Resolve provider name, base_url, api_key, and optional headers from env."""
    provider = detect_provider()
    headers: Dict[str, str] = {}

    if provider == "custom":
        base_url = os.environ.get("LLM_BASE_URL", "").strip()
        api_key = os.environ.get("LLM_API_KEY", "").strip()
        return {"provider": "custom", "base_url": base_url, "api_key": api_key, "headers": headers}

    preset = PROVIDER_PRESETS[provider]
    base_url = os.environ.get("LLM_BASE_URL", "").strip() or preset["base_url"]
    api_key = (
        os.environ.get("LLM_API_KEY", "").strip()
        or os.environ.get(preset["key_env"], "").strip()
    )
    if provider == "openrouter":
        headers = {
            "HTTP-Referer": os.environ.get("OPENROUTER_SITE_URL", "https://jobshield.app"),
            "X-Title": "JobShield",
        }
    return {"provider": provider, "base_url": base_url, "api_key": api_key, "headers": headers}


def get_model_name(role: str) -> str:
    """
    Resolve model slug for 'extraction', 'orchestrator', or 'synthesis'.
    Checks LLM_{ROLE}_MODEL -> FIREWORKS_{ROLE}_MODEL (when provider is fireworks
    or as legacy fallback) -> extraction fallback for orchestrator -> provider default.
    """
    role_upper = role.upper()
    explicit = os.environ.get(f"LLM_{role_upper}_MODEL", "").strip()
    if explicit:
        return explicit

    provider = detect_provider()
    fw_override = os.environ.get(f"FIREWORKS_{role_upper}_MODEL", "").strip()
    if fw_override and provider == "fireworks":
        return fw_override

    if role == "orchestrator":
        ext_override = os.environ.get("LLM_EXTRACTION_MODEL", "").strip()
        if ext_override:
            return ext_override
        fw_ext = os.environ.get("FIREWORKS_EXTRACTION_MODEL", "").strip()
        if fw_ext and provider == "fireworks":
            return fw_ext

    if provider in PROVIDER_PRESETS:
        return PROVIDER_PRESETS[provider]["default_models"].get(
            role, PROVIDER_PRESETS[provider]["default_models"]["extraction"]
        )
    return "openrouter/free"


def is_llm_configured() -> bool:
    """Return True if an API key is configured for the resolved provider."""
    cfg = resolve_llm_config()
    return bool(cfg["api_key"] and cfg["base_url"])


def get_active_provider_summary() -> Dict[str, Any]:
    """Return non-secret summary of active provider and model slugs."""
    provider = detect_provider()
    return {
        "provider": provider,
        "extraction_model": get_model_name("extraction"),
        "orchestrator_model": get_model_name("orchestrator"),
        "synthesis_model": get_model_name("synthesis"),
    }


def get_llm_client() -> OpenAI:
    """Create an OpenAI-compatible client for the active provider."""
    cfg = resolve_llm_config()
    provider = cfg["provider"]
    if not cfg["api_key"]:
        key_hint = (
            PROVIDER_PRESETS[provider]["key_env"]
            if provider in PROVIDER_PRESETS
            else "LLM_API_KEY"
        )
        raise RuntimeError(
            f"{key_hint} not set for provider '{provider}'. "
            "Copy .env.example to .env and configure OPENROUTER_API_KEY, NVIDIA_API_KEY, or FIREWORKS_API_KEY."
        )
    if not cfg["base_url"]:
        raise RuntimeError("LLM_BASE_URL must be set when LLM_PROVIDER=custom.")

    kwargs: Dict[str, Any] = {
        "api_key": cfg["api_key"],
        "base_url": cfg["base_url"],
        "timeout": DEFAULT_LLM_TIMEOUT_SECONDS,
    }
    if cfg["headers"]:
        kwargs["default_headers"] = cfg["headers"]
    return OpenAI(**kwargs)


def get_fireworks_client() -> OpenAI:
    """Backwards-compatible alias delegating to get_llm_client()."""
    return get_llm_client()


def parse_json_object(content: Optional[str]) -> Dict[str, Any]:
    """
    Parse a JSON object from an LLM completion string, stripping markdown code
    fences or surrounding prose if the model ignored JSON-only instructions.
    """
    text = (content or "").strip()
    if not text:
        raise ValueError("LLM returned empty response content.")

    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        parsed = json.loads(text[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("Could not extract valid JSON object from LLM response.")
