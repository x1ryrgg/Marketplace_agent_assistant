import os
from dotenv import load_dotenv

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse

from backend.agent.rag.clients.embedding_client import EmbeddingClient
from backend.agent.rag.data import documents

from backend.core.config import agent_settings

load_dotenv()


qdrant_client = QdrantClient(
        url="http://localhost:6333"
    )

COLLECTION_NAME = "shop_knowledge"


class QdrantRepository:
    def __init__(self, qdrant_client: QdrantClient,
                 embedding_client: EmbeddingClient,
                 collection_name: str):
        self.qdrant_client = qdrant_client
        self.embedding_client = embedding_client
        self.collection_name = collection_name

    def create_collection(self, distance: models.Distance):
        size = self.embedding_client.get_embedding_size()

        self.qdrant_client.create_collection(
            collection_name=self.collection_name,
            vectors_config=models.VectorParams(
                size=size,
                distance=distance
            )
        )

        return {
            "status": "success",
            "collection_name": self.collection_name,
            "size": size,
            "distance": distance,
        }

    def add_documents(self, chunks: list[dict]):
        points = []

        for chunk in chunks:
            embedding = self.embedding_client.get_embedding(
                text=chunk["text"],
                text_type="doc"
            )

            point = models.PointStruct(
                id=chunk["id"],
                vector=embedding,
                payload={
                    "text": chunk["text"],
                    "document_id": chunk["document_id"],
                    "category": chunk["category"],
                    "chunk_index": chunk["chunk_index"]
                }
            )

            points.append(point)

        if not points:
            return []

        try:
            self.qdrant_client.upsert(
                collection_name=self.collection_name,
                points=points
            )
        except UnexpectedResponse:
            raise f"Нет подключения к vector database."
        except Exception as exc:
            print(f"Ошибка обработки запроса к vector database: {exc}")

        print("Количество проиндексированных:", len(points))

        return points

    def search(self, query: str,
               limit: int = 5,
               category_value: str | None = None,
               score_threshold: float | None = None):
        query_embedding = self.embedding_client.get_embedding(
            text=query,
            text_type="query"
        )

        query_params = {
            "collection_name": self.collection_name,
            "query": query_embedding,
            "limit": limit,
        }

        if category_value:
            query_params["query_filter"] = models.Filter(
                must=[
                    models.FieldCondition(
                        key="category",
                        match=models.MatchValue(value=category_value)
                    )
                ]
            )

        if score_threshold is not None:
            query_params["score_threshold"] = score_threshold

        try:
            search_result = self.qdrant_client.query_points(**query_params)
        except UnexpectedResponse:
            raise f"Нет подключения к vector database."
        except Exception as exc:
            print(f"Ошибка обработки запроса к vector database: {exc}")

        result = [{
            "id": point.id,
            "score": point.score,
            "payload": point.payload,
        } for point in search_result.points]

        return result

    def delete_document(self, document_id: int):
        try:
            self.qdrant_client.delete(
                collection_name=self.collection_name,
                points_selector=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id)
                        )
                    ]
                )
            )

            print(f"Документ #{document_id} коллекции {self.collection_name} успешно удален.")
        except UnexpectedResponse:
            raise f"Нет подключения к vector database."
        except Exception as exc:
            print(f"Ошибка при удалении документов {document_id} коллекции {self.collection_name}: {exc}")



if __name__ == "__main__":
    embedding_client = EmbeddingClient(
        api_key=agent_settings.YANDEX_API_KEY,
        folder_id=agent_settings.YANDEX_FOLDER_ID,
    )

    with embedding_client as client:
        qdrant_repository = QdrantRepository(
            qdrant_client=qdrant_client,
            embedding_client=client,
            collection_name=COLLECTION_NAME
        )

        # qdrant_repository.create_collection(distance=models.Distance.COSINE)

        # qdrant_repository.add_documents(chunks=documents)

        result = qdrant_repository.search(query='сколько дней на возврат есть?', score_threshold=0.4)

        for result in result:
            print(f"ID: {result['id']}")
            print(f"Score: {result['score']}")
            print(f"Text: {result['payload']['text']}")
            print("\n")



