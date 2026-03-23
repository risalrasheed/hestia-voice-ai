import json
import os
from pathlib import Path

import weaviate
from weaviate.classes.config import Configure, DataType, Property
from sentence_transformers import SentenceTransformer

WEAVIATE_HOST = os.getenv("WEAVIATE_HOST", "localhost")
WEAVIATE_HTTP_PORT = int(os.getenv("WEAVIATE_HTTP_PORT", "8080"))
WEAVIATE_GRPC_PORT = int(os.getenv("WEAVIATE_GRPC_PORT", "50051"))

FAQ_JSONL = Path(__file__).parent / "faq.jsonl"
COLLECTION_NAME = "FAQ"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def load_faqs():
    faqs = []
    with open(FAQ_JSONL, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                faqs.append(json.loads(line))
    return faqs


def embed_texts(model, texts):
    return model.encode(texts, show_progress_bar=True, normalize_embeddings=True)


def setup_collection(client):
    if client.collections.exists(COLLECTION_NAME):
        print(f"Collection '{COLLECTION_NAME}' already exists. Deleting and recreating...")
        client.collections.delete(COLLECTION_NAME)

    client.collections.create(
        name=COLLECTION_NAME,
        properties=[
            Property(name="question", data_type=DataType.TEXT),
            Property(name="answer", data_type=DataType.TEXT),
        ],
        vectorizer_config=Configure.Vectorizer.none(),
    )
    print(f"Collection '{COLLECTION_NAME}' created.")


def ingest(client, model, faqs):
    collection = client.collections.get(COLLECTION_NAME)

    texts = [f"{faq['question']} {faq['answer']}" for faq in faqs]
    print(f"Embedding {len(texts)} FAQs with {MODEL_NAME}...")
    embeddings = embed_texts(model, texts)

    with collection.batch.dynamic() as batch:
        for faq, vector in zip(faqs, embeddings):
            batch.add_object(
                properties={
                    "question": faq["question"],
                    "answer": faq["answer"],
                },
                vector=vector.tolist(),
            )

    print(f"Ingested {len(faqs)} FAQs into Weaviate collection '{COLLECTION_NAME}'.")


def main():
    print(f"Loading embedding model: {MODEL_NAME}")
    model = SentenceTransformer(MODEL_NAME)

    print(f"Connecting to Weaviate at {WEAVIATE_HOST}:{WEAVIATE_HTTP_PORT}...")
    client = weaviate.connect_to_local(
        host=WEAVIATE_HOST,
        port=WEAVIATE_HTTP_PORT,
        grpc_port=WEAVIATE_GRPC_PORT,
    )

    try:
        faqs = load_faqs()
        print(f"Loaded {len(faqs)} FAQs from {FAQ_JSONL}")
        setup_collection(client)
        ingest(client, model, faqs)
        print("Ingestion complete!")
    finally:
        client.close()


if __name__ == "__main__":
    main()
