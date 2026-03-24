import asyncio
import os

import weaviate
from sentence_transformers import SentenceTransformer

WEAVIATE_HOST = os.getenv("WEAVIATE_HOST", "localhost")
WEAVIATE_HTTP_PORT = int(os.getenv("WEAVIATE_HTTP_PORT", "8080"))
WEAVIATE_GRPC_PORT = int(os.getenv("WEAVIATE_GRPC_PORT", "50051"))

COLLECTION_NAME = "FAQ"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _search_faqs_sync(query: str, limit: int = 3) -> str:
    model = _get_model()
    query_vector = model.encode(query, normalize_embeddings=True).tolist()

    client = weaviate.connect_to_local(
        host=WEAVIATE_HOST,
        port=WEAVIATE_HTTP_PORT,
        grpc_port=WEAVIATE_GRPC_PORT,
    )
    try:
        collection = client.collections.get(COLLECTION_NAME)
        results = collection.query.near_vector(
            near_vector=query_vector,
            limit=limit,
            return_properties=["question", "answer"],
        )

        if not results.objects:
            return "No relevant FAQ entries found."

        lines = []
        for obj in results.objects:
            lines.append(
                f"Q: {obj.properties['question']}\nA: {obj.properties['answer']}"
            )
        return "\n\n".join(lines)
    finally:
        client.close()


async def search_faqs(query: str) -> str:
    """Search the Hestia '26 FAQ knowledge base for answers to questions about the fest, including registration, events, venue, fees, and contacts."""
    return await asyncio.to_thread(_search_faqs_sync, query)
