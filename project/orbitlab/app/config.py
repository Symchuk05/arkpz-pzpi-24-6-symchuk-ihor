from __future__ import annotations

import os


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./orbitlab.db")
SECRET_KEY = os.getenv("SECRET_KEY", "orbitlab-dev-secret-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))

LED_VOLTAGE_V = float(os.getenv("LED_VOLTAGE_V", "5.0"))
ANOMALY_Z_SCORE = float(os.getenv("ANOMALY_Z_SCORE", "2.5"))
OFFLINE_MINUTES = int(os.getenv("OFFLINE_MINUTES", "5"))

DEFAULT_LIMIT_CURRENT_A = float(os.getenv("DEFAULT_LIMIT_CURRENT_A", "0.60"))
DEFAULT_LIMIT_TEMP_C = float(os.getenv("DEFAULT_LIMIT_TEMP_C", "55.0"))
DEFAULT_LIMIT_DEFICIT_PCT = float(os.getenv("DEFAULT_LIMIT_DEFICIT_PCT", "35.0"))

LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "20"))

# Запасні моделі OpenRouter: безкоштовні слоти часто знімають або лімітують,
# тому перебираємо їх по черзі, доки одна не відповість.
OPENROUTER_FALLBACK_MODELS = (
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
)


def llm_candidates() -> list[dict[str, str]]:
    """Список OpenAI-сумісних конфігурацій у порядку переваги.

    Явні LLM_BASE_URL/LLM_API_KEY -> Gemini (OpenAI-сумісний шлях) ->
    OpenRouter/OpenAI з OPENAI_BASE_URL/OPENAI_MODEL і запасними моделями.
    Порожній список означає роботу без моделі (лише правила). Ключі беруться
    виключно з env; LLM_PROVIDER=rules примусово вимикає LLM.
    """
    mode = _env("LLM_PROVIDER").lower() or "auto"
    if mode in {"rules", "rule-based", "none", "off", "disabled"}:
        return []

    result: list[dict[str, str]] = []
    explicit_base = _env("LLM_BASE_URL")
    explicit_key = _env("LLM_API_KEY")
    if explicit_base and explicit_key:
        result.append(
            {
                "base_url": explicit_base.rstrip("/"),
                "api_key": explicit_key,
                "model": _env("LLM_MODEL") or "gpt-4o-mini",
            }
        )

    gemini_key = _env("GEMINI_API_KEY")
    if gemini_key and mode in {"auto", "gemini"}:
        result.append(
            {
                "base_url": explicit_base.rstrip("/")
                or "https://generativelanguage.googleapis.com/v1beta/openai",
                "api_key": gemini_key,
                "model": _env("LLM_MODEL") or "gemini-2.0-flash",
            }
        )

    openrouter_key = _env("OPENROUTER_API_KEY")
    openai_key = _env("OPENAI_API_KEY")
    if mode in {"auto", "openrouter", "openai"} and (openrouter_key or openai_key):
        base = explicit_base or _env("OPENAI_BASE_URL") or "https://openrouter.ai/api/v1"
        key = openrouter_key or openai_key
        primary = _env("LLM_MODEL") or _env("OPENAI_MODEL")
        models = [primary] if primary else []
        if "openrouter.ai" in base:
            models.extend(model for model in OPENROUTER_FALLBACK_MODELS if model not in models)
        for model in models:
            result.append({"base_url": base, "api_key": key, "model": model})
    return result


LLM_CANDIDATES = llm_candidates()
LLM_MODEL = LLM_CANDIDATES[0]["model"] if LLM_CANDIDATES else ""
LLM_PROVIDER = "llm" if LLM_CANDIDATES else "rule-based"
