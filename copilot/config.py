import os
from datetime import date
from typing import Any

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.rate_limiters import InMemoryRateLimiter


def get_model() -> Any:
    """Create the configured chat model with an in-memory request limiter."""
    load_dotenv()
    if not os.getenv("GOOGLE_API_KEY"):
        raise ValueError("GOOGLE_API_KEY is missing. Set it in .env before starting chat.")

    model_name = os.getenv("MODEL_NAME")
    if not model_name:
        raise ValueError("MODEL_NAME is missing. Set it in .env before starting chat.")
    requests_per_minute = float(os.getenv("REQUESTS_PER_MINUTE", "10"))
    if requests_per_minute <= 0:
        raise ValueError("REQUESTS_PER_MINUTE must be greater than zero.")
    rate_limiter = InMemoryRateLimiter(requests_per_second=requests_per_minute / 60)
    return init_chat_model(model_name, rate_limiter=rate_limiter)


def store_today() -> date:
    """Return the fixed project date from the client brief."""
    return date(2026, 12, 21)
