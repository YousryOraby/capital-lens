"""Small helpers for stable run and step identifiers."""

import os
from uuid import uuid4
from core.settings import Settings


def new_run_id() -> str:
    return str(uuid4())


def new_step_id() -> str:
    return str(uuid4())


def configure_tracing(settings: Settings) -> None:
    """Pass optional LangSmith settings through to LangChain's tracing hooks."""
    os.environ["LANGSMITH_TRACING"] = str(settings.langsmith_tracing).lower()
    if settings.langsmith_endpoint:
        os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint
    if settings.langsmith_api_key:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    if settings.langsmith_project:
        os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
