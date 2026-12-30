from backend.agent.rag.clients.embedding_client import EmbeddingClient


def index_documents(
    documents: list[dict],
    embedding_client: EmbeddingClient,
) -> list[dict]:

    indexed_documents = []

    for document in documents:
        embedding = embedding_client.get_embedding(
            text=document["text"],
            text_type="doc",
        )

        indexed_documents.append({
            **document,
            "embedding": embedding,
        })

    return indexed_documents
