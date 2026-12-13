import os
from dotenv import load_dotenv

from backend.agent.rag.clients import EmbeddingClient
from backend.agent.rag.clients import LLMClient
from qdrant_client import QdrantClient
from backend.agent.rag.repositories.qdrant import QdrantRepository, COLLECTION_NAME
from backend.agent.rag.services import RAGService
from backend.agent.rag.services import ContextBuilder

from backend.core.config import agent_settings

load_dotenv()

embedding_client = EmbeddingClient(
    api_key=agent_settings.YANDEX_API_KEY,
    folder_id=agent_settings.YANDEX_FOLDER_ID,
)

qdrant_client = QdrantClient(
    url=agent_settings.VECTOR_DB_HOST
)

llm_client = LLMClient(
    api_key=os.environ["YANDEX_API_KEY"],
    folder_id=os.environ["YANDEX_FOLDER_ID"],
)



queries = [
            "До скольки работает поддеркжка?",
            "у меня есть карта лояльности, что она дает?",
            "хочу сделать возврат товара, но потерял бумажный чек, что делать?",
            "Через сколько могу вернуть товар?"
        ]

if __name__ == "__main__":
    with embedding_client:
        qdrant_repository = QdrantRepository(
            qdrant_client=qdrant_client,
            embedding_client=embedding_client,
            collection_name=COLLECTION_NAME
        )

        context_builder = ContextBuilder()

        rag_service = RAGService(
            qdrant_repository=qdrant_repository,
            context_builder=context_builder,
            llm_client=llm_client
        )

        query = "хочу сделать возврат товара, но потерял бумажный чек, что делать?"

        result = rag_service.ask(query=query)

        print(result)



