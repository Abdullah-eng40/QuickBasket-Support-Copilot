import os
import sys
from datetime import date
from typing import Any

from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain.chat_models import init_chat_model
from langchain_core.rate_limiters import InMemoryRateLimiter
from pinecone import Pinecone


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


def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    """Create Gemini embeddings using the configured output dimension."""
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GOOGLE_API_KEY is missing. Set it in .env before indexing help pages.")

    model_name = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
    dimension = int(os.getenv("EMBEDDING_DIM", "768"))
    if dimension <= 0:
        raise ValueError("EMBEDDING_DIM must be greater than zero.")
    return GoogleGenerativeAIEmbeddings(
        model=model_name,
        output_dimensionality=dimension,
        google_api_key=api_key,
    )


def get_vector_client() -> Pinecone:
    """Create a Pinecone client using the key from the backend environment."""
    load_dotenv()
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        raise ValueError("PINECONE_API_KEY is missing. Set it in .env before using Pinecone.")
    return Pinecone(api_key=api_key)


def _check_rag_setup() -> None:
    embeddings = get_embeddings()
    vector_client = get_vector_client()
    dimension = len(embeddings.embed_query("QuickBasket help center setup check"))
    print(f"Embedding length: {dimension}")
    if vector_client:
        print("Pinecone OK")


def store_today() -> date:
    """Return the fixed project date from the client brief."""
    return date(2026, 12, 21)


if __name__ == "__main__":
    if sys.argv[1:] == ["rag"]:
        _check_rag_setup()
    else:
        get_model()
        print("Model OK")
