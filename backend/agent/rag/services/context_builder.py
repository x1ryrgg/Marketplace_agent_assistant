class ContextBuilder:
    def build(self, search_results: list[dict]) -> str:
        chunks = [
            result["payload"]["text"]
            for result in search_results
            if result.get("payload") and result["payload"].get("text")
        ]

        return "\n\n".join(chunks)

