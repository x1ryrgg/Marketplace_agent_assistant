from backend.agent.rag.repositories.qdrant import QdrantRepository
from backend.agent.rag.services.context_builder import ContextBuilder


NO_RESULT_TEXT = "В базе знаний не найдена подходящая информация, которая помогла бы ответить на ваш вопрос."

class RAGService:
    def __init__(
        self,
        qdrant_repository: QdrantRepository,
        context_builder: ContextBuilder,
    ):
        self.qdrant_repository = qdrant_repository
        self.context_builder = context_builder

    async def ask(self, query: str, category: str | None = None) -> dict:
        search_results = await self.qdrant_repository.search(
            query=query,
            category_value=category,
            limit=5,
            score_threshold=0.4
        )
        #
        # for result in search_results:
        #     print(
        #         f"ID: {result['id']} | "
        #         f"Score: {result['score']:.4f} | "
        #         f"Text: {result['payload']['text']}"
        #     )
        # print("\n\n")

        context = self.context_builder.build(search_results=search_results)

        if not context:
            return {
                "found": False,
                "context": NO_RESULT_TEXT,
            }

        return {
            "found": True,
            "context": context,
        }


if __name__ == "__main__":
    pass
