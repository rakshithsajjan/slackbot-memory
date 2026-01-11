"""
OpenAI embeddings utilities.
"""

import os
from typing import List

import numpy as np

try:
    from openai import OpenAI
except ImportError as exc:  # pragma: no cover - import is validated at runtime
    raise ImportError(
        "The 'openai' package is required for embeddings. "
        "Install it with `pip install openai`."
    ) from exc


_client: "OpenAI | None" = None

# Default embedding model
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"


def _get_client() -> "OpenAI":
    """
    Lazily create and return a shared OpenAI client.
    """
    global _client
    if _client is None:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY environment variable not set")
        _client = OpenAI(api_key=api_key)
    return _client


def embed_texts(texts: List[str], model: str) -> np.ndarray:
    """
    Embed a list of texts using the OpenAI embeddings API.

    Returns a NumPy array of shape (n_texts, dim) with float32 embeddings.
    """
    if not texts:
        return np.zeros((0, 0), dtype="float32")

    client = _get_client()
    response = client.embeddings.create(model=model, input=texts)

    # Support both the newer object-style response and potential dict-like
    # responses defensively.
    try:
        data = response.data  # type: ignore[attr-defined]
        vectors = [item.embedding for item in data]  # type: ignore[union-attr]
    except AttributeError:
        data = response["data"]  # type: ignore[index]
        vectors = [item["embedding"] for item in data]

    return np.array(vectors, dtype="float32")

