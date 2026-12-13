from backend.agent.rag.repositories.qdrant import QdrantRepository
from backend.agent.rag.services.context_builder import ContextBuilder
from backend.agent.rag.clients.llm_client import LLMClient


NO_RESULT_TEXT = "К сожалению, в базе знаний нет информации, которая помогла бы ответить на ваш вопрос."

class RAGService:
    def __init__(
        self,
        qdrant_repository: QdrantRepository,
        context_builder: ContextBuilder,
        llm_client: LLMClient,
    ):
        self.qdrant_repository = qdrant_repository
        self.context_builder = context_builder
        self.llm_client = llm_client


    def ask(self, query: str, category: str | None = None) -> str:
        search_results = self.qdrant_repository.search(
            query=query,
            category_value=category,
            limit=5,
            score_threshold=0.39
        )

        for result in search_results:
            print(
                f"ID: {result['id']} | "
                f"Score: {result['score']:.4f} | "
                f"Text: {result['payload']['text']}"
            )
        print("\n\n")

        context = self.context_builder.build(search_results=search_results)

        print("context:", context)
        print("\n\n")

        if not context:
            return NO_RESULT_TEXT

        input_data = self.context_builder.setup_llm_data(context=context, query=query)

        response = self.llm_client.get_response(input_data=input_data)
        output_text = response.output_text

        return output_text


if __name__ == "__main__":
    pass
