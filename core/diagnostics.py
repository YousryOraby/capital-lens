"""User-safe status messages for model and workflow fallback paths."""


def _get(item, key, default=None):
    return item.get(key, default) if isinstance(item, dict) else getattr(item, key, default)


def review_fallback_notice(trace, reviews) -> str | None:
    fallback_steps = [step for step in trace if "fallback" in str(_get(step, "step_type", "")).lower()]
    review_fallbacks = any(
        "model review unavailable" in str(risk).lower()
        for review in reviews
        for risk in _get(review, "risks", [])
    )
    if not fallback_steps and not review_fallbacks:
        return None

    details = " ".join(str(_get(step, "content", "")).lower() for step in fallback_steps)
    if "rate limit" in details or "ratelimiterror" in details or "429" in details:
        return ("Groq rate-limited this review. Deterministic fallback logic was used; "
                "try again later or check the Groq quota in your account.")
    return ("The live model could not complete part of this review, so deterministic fallback logic was used. "
            "Check the workflow trace before relying on model comments.")


def safe_trace_content(step) -> str:
    """Hide raw provider errors and account details while retaining the cause."""
    content = str(_get(step, "content", ""))
    step_type = str(_get(step, "step_type", ""))
    lowered = content.lower()
    if step_type == "fallback":
        if "rate limit" in lowered or "ratelimiterror" in lowered or "429" in lowered:
            return "Groq rate-limit response (HTTP 429); deterministic fallback used."
        return "Live supervisor unavailable; deterministic workflow fallback used."
    if step_type == "review_fallback":
        return "A specialist response was missing; deterministic fallback used for this review."
    return content
