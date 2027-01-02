import asyncio
from qdrant_client import AsyncQdrantClient, models

from backend.agent.rag.clients.embedding_client import EmbeddingClient
from backend.agent.rag.dependencies import get_active_collection_name
from backend.api.schemas.vector_database import QdrantDistanceType


class QdrantRepository:
    """ Интерфейс для работы с qdrant """

    def __init__(
        self,
        qdrant_client: AsyncQdrantClient,
        embedding_client: EmbeddingClient,
        collection_name: str,
    ):
        self.qdrant_client = qdrant_client
        self.embedding_client = embedding_client
        self.collection_name = collection_name

    def _resolve_collection_name(self, collection_name: str | None = None) -> str:
        """Возвращает переданное имя или коллекцию по умолчанию"""
        name = collection_name or self.collection_name
        name = name.strip()

        if not name:
            raise ValueError("Название коллекции не может быть пустым")

        return name

    async def create_collection(
            self,
            collection_name: str,
            distance: QdrantDistanceType = QdrantDistanceType.COSINE,
    ) -> dict:
        """Создание коллекции."""

        name = self._resolve_collection_name(collection_name)

        size = await self.embedding_client.get_embedding_size()

        distance_type = models.Distance(distance)

        await self.qdrant_client.create_collection(
            collection_name=name,
            vectors_config=models.VectorParams(
                size=size,
                distance=distance_type,
            ),
        )

        return {
            "name": name,
            "status": "created",
            "vector_size": size,
            "distance": distance_type.value,
        }

    async def search(
        self,
        query: str,
        limit: int = 5,
        category_value: str | None = None,
        score_threshold: float | None = None,
    ) -> list[dict]:
        """ Поиск подходящих записей по запросу """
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


    async def add_points(self, chunks: list[dict], collection_name: str | None = None) -> list[models.PointStruct]:
        """ Добавление point-ов (записей) в коллекцию """
        if not chunks:
            return []

        name = self._resolve_collection_name(collection_name=collection_name)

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

        await self.qdrant_client.upsert(
            collection_name=name,
            points=points,
        )

        return points

    async def delete_points(self, point_ids: list[int], collection_name: str | None = None) -> None:
        """ Удаление записи по document_id """
        if not point_ids:
            return []

        name = self._resolve_collection_name(collection_name=collection_name)

        await self.qdrant_client.delete(
            collection_name=name,
            points_selector=models.PointIdsList(
                points=point_ids,
            ),
            wait=True,
        )

    async def delete_document(self, document_ids: list[int]) -> None:
        """ Удаление записи по document_id """
        if not document_ids:
            return []

        name = self._resolve_collection_name(collection_name=collection_name)

        await self.qdrant_client.delete(
            collection_name=name,
            points_selector=models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchValue(value=document_ids),
                    )
                ]
            ),
        )

    async def get_collections(self):
        """ Получение всех существующих коллекций """
        response = await self.qdrant_client.get_collections()
        return [collection.name for collection in response.collections]

    async def get_collection_info(self, collection_name: str | None = None) -> dict:
        """Возвращает информацию о выбранной коллекции """
        name = self._resolve_collection_name(collection_name=collection_name)

        info = await self.qdrant_client.get_collection(
            collection_name=name,
        )

        return {
            "name": name,
            "status": str(info.status),
            "optimizer_status": str(info.optimizer_status),
            "points_count": info.points_count,
            "indexed_vectors_count": info.indexed_vectors_count,
            "segments_count": info.segments_count,
            "config": info.config.model_dump(mode="json"),
            "payload_schema": {
                key: value.model_dump(mode="json")
                for key, value in (info.payload_schema or {}).items()
            },
        }

    async def get_points(
            self,
            collection_name: str,
            limit: int = 20,
            offset: int | str | None = None,
    ) -> dict:
        """
        Возвращает точки коллекции с пагинацией

        offset — идентификатор, полученный в next_page_offset
        предыдущего запроса.
        """
        if not 1 <= limit <= 100:
            raise ValueError("limit должен быть в диапазоне от 1 до 100")

        name = self._resolve_collection_name(collection_name=collection_name)

        points, next_page_offset = await self.qdrant_client.scroll(
            collection_name=name,
            limit=limit,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )

        return {
            "points": [
                {
                    "id": point.id,
                    "payload": point.payload,
                }
                for point in points
            ],
            "next_page_offset": next_page_offset,
        }


if __name__ == "__main__":
    from backend.agent.rag.data import documents
    from backend.agent.rag.clients import embedding_client
    from backend.core.config import agent_settings
    from backend.core.database import async_session_maker

    async def collection_name_getter():
        async with async_session_maker() as session:
            collection_name = await get_active_collection_name(session)

            return collection_name


    collection_name = asyncio.run(collection_name_getter())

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
        collection_name=collection_name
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
        res = await repository.get_collections()

        return res

    result = asyncio.run(main())

    print(result)

