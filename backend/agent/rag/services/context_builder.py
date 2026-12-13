class ContextBuilder:
    def build(self, search_results: list[dict]) -> str:
        context = "\n\n".join(
            result["payload"]["text"]
            for result in search_results
        )

        if not context:
            return ""
        return context

    def setup_llm_data(self, context: str, query: str) -> str:
        input_data = f"""
        Контекст из базы знаний:

        {context}

        Вопрос пользователя:

        {query}
        """

        return input_data
