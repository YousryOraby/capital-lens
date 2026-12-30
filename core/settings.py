from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    groq_temperature: float = 0.0
    groq_max_retries: int = 2
    # A supervisor turn plus three worker handoffs and typed review responses
    # need more than the default 20 graph transitions with local models.
    max_agent_steps: int = 80
    llm_provider: str = "groq"
    ollama_base_url: str = "http://127.0.0.1:11437"
    ollama_model: str = "qwen2.5:7b"
    langsmith_tracing: bool = False
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_api_key: str = ""
    langsmith_project: str = "capital-lens"
    enable_web_search: bool = False

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
