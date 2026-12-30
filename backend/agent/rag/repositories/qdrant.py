import asyncio
from qdrant_client import AsyncQdrantClient, models

from backend.agent.rag.clients.embedding_client import EmbeddingClient


COLLECTION_NAME = "shop_knowledge"


class QdrantRepository:
    def __init__(
        self,
        qdrant_client: AsyncQdrantClient,
        embedding_client: EmbeddingClient,
        collection_name: str = COLLECTION_NAME,
    ):
        self.qdrant_client = qdrant_client
        self.embedding_client = embedding_client
        self.collection_name = collection_name

    async def create_collection(
        self,
        distance: models.Distance = models.Distance.COSINE,
    ) -> dict:
        size = await self.embedding_client.get_embedding_size()

        await self.qdrant_client.create_collection(
            collection_name=self.collection_name,
            vectors_config=models.VectorParams(
                size=size,
                distance=distance,
            ),
        )

        return {
            "status": "success",
            "collection_name": self.collection_name,
            "size": size,
            "distance": distance,
        }

    async def add_documents(
        self,
        chunks: list[dict],
    ) -> list[models.PointStruct]:
        points = []

        for index, chunk in enumerate(chunks):
            embedding = await self.embedding_client.get_embedding(
                text=chunk["text"],
                text_type="doc",
            )

            point = models.PointStruct(
                id=chunk["id"],
                vector=embedding,
                payload={
                    "text": chunk["text"],
                    "document_id": chunk["document_id"],
                    "category": chunk["category"],
                    "chunk_index": chunk["chunk_index"],
                },
            )

            points.append(point)

            # Небольшая пауза между запросами к Embedding API
            if index < len(chunks) - 1:
                await asyncio.sleep(1)

        if not points:
            return []

        await self.qdrant_client.upsert(
            collection_name=self.collection_name,
            points=points,
        )

        return points

    async def search(
        self,
        query: str,
        limit: int = 5,
        category_value: str | None = None,
        score_threshold: float | None = None,
    ) -> list[dict]:
        query_embedding = await self.embedding_client.get_embedding(
            text=query,
            text_type="query",
        )

        query_filter = None

        if category_value:
            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="category",
                        match=models.MatchValue(value=category_value),
                    )
                ]
            )

        search_result = await self.qdrant_client.query_points(
            collection_name=self.collection_name,
            query=query_embedding,
            query_filter=query_filter,
            limit=limit,
            score_threshold=score_threshold,
        )

        return [
            {
                "id": point.id,
                "score": point.score,
                "payload": point.payload,
            }
            for point in search_result.points
        ]

    async def delete_document(
        self,
        document_id: int,
    ) -> None:
        await self.qdrant_client.delete(
            collection_name=self.collection_name,
            points_selector=models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchValue(value=document_id),
                    )
                ]
            ),
        )


if __name__ == "__main__":
    from backend.agent.rag.data import documents
    from backend.agent.rag.clients import embedding_client
    from backend.core.config import agent_settings

    embedding_client = embedding_client.EmbeddingClient(
        api_key=agent_settings.YANDEX_API_KEY,
        folder_id=agent_settings.YANDEX_FOLDER_ID
    )

    qdrant_client = AsyncQdrantClient(
        url=agent_settings.QDRANT_DB_URL,
    )

    repository = QdrantRepository(
        embedding_client=embedding_client,
        qdrant_client=qdrant_client,
        collection_name=COLLECTION_NAME
    )

    # async def main():
    #     result = await repository.search(
    #         query="Есть ли бесплатная доставка?",
    #         score_threshold=0.35,
    #         category_value="payment"
    #     )
    #
    #     return result

    async def main():
        await repository.add_documents(chunks=documents)

    result = asyncio.run(main())

