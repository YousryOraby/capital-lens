from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama
from core.settings import Settings
import json
from urllib.request import urlopen


def build_chat_model(settings: Settings):
    if settings.llm_provider.lower() == "ollama":
        return ChatOllama(base_url=settings.ollama_base_url, model=settings.ollama_model, temperature=settings.groq_temperature)
    if not settings.groq_api_key:
        return None
    return ChatGroq(api_key=settings.groq_api_key, model=settings.groq_model,
                    temperature=settings.groq_temperature, max_retries=settings.groq_max_retries)


def ollama_model_available(settings: Settings) -> bool:
    """Check whether the configured Ollama server has the requested model loaded in its catalog."""
    try:
        with urlopen(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=1.5) as response:
            models = json.loads(response.read().decode("utf-8")).get("models", [])
        return any(item.get("name") == settings.ollama_model for item in models)
    except Exception:
        return False
