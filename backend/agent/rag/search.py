import numpy as np

from rag_app.clients.embedding_client import EmbeddingClient
from indexing import index_documents


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float],
) -> float:

    a = np.array(vector_a, dtype=np.float32)
    b = np.array(vector_b, dtype=np.float32)

    denominator = np.linalg.norm(a) * np.linalg.norm(b)

    if denominator == 0:
        raise ValueError("Нулевой вектор")

    return float(np.dot(a, b) / denominator)


def semantic_search(
    query: str,
    documents: list[dict],
    embedding_client: EmbeddingClient,
    top_k: int = 3,
) -> list[dict]:

    query_embedding = embedding_client.get_embedding(
        text=query,
        text_type="query",
    )

    results = []

    indexed_documents = index_documents(
        documents=documents,
        embedding_client=embedding_client,
    )

    for document in indexed_documents:
        similarity = cosine_similarity(
            query_embedding,
            document["embedding"],
        )

        results.append({
            "id": document["id"],
            "text": document["text"],
            "similarity": similarity,
        })

    results.sort(
        key=lambda item: item["similarity"],
        reverse=True,
    )

    return results[:top_k]


if __name__ == "__main__":
    pass
    # with embedding_client as client:
    #     results = semantic_search(
    #         query=query_3,
    #         documents=documents,
    #         embedding_client=client,
    #         top_k=3,
    #     )
    #
    # for result in results:
    #     print(
    #         f"ID: {result['id']}",
    #         f"Similarity: {result['similarity']:.4f}",
    #         f"Text: {result['text']}",
    #         sep="\n",
    #     )



