import asyncio
import httpx

from backend.core.logging_settings import logger


class EmbeddingClient:
    MAX_RETRIES = 5
    RETRY_DELAY = 2
    TIMEOUT = 30.0

    API_URL = (
        "https://ai.api.cloud.yandex.net/foundationModels/v1/textEmbedding"
    )

    def __init__(self, api_key: str, folder_id: str):
        if not api_key or not api_key.strip():
            raise ValueError("API key не должен быть пустым")

        if not folder_id or not folder_id.strip():
            raise ValueError("Folder ID не должен быть пустым")

        self.folder_id = folder_id

        self.doc_model_uri = f"emb://{folder_id}/text-search-doc/latest"
        self.query_model_uri = f"emb://{folder_id}/text-search-query/latest"

        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.TIMEOUT),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "x-folder-id": folder_id,
            },
        )

    async def get_embedding(
        self,
        text: str,
        text_type: str = "doc",
    ) -> list[float]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Текст не должен быть пустым")

        if text_type not in {"doc", "query"}:
            raise ValueError("Неизвестный тип текста")

        model_uri = (
            self.doc_model_uri
            if text_type == "doc"
            else self.query_model_uri
        )

        payload = {
            "modelUri": model_uri,
            "text": text,
        }

        last_error: Exception | None = None

        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                response = await self.client.post(
                    self.API_URL,
                    json=payload,
                )
                response.raise_for_status()

                data = response.json()
                embedding = data.get("embedding")

                if not isinstance(embedding, list) or not embedding:
                    raise ValueError(
                        "Yandex API вернул некорректный embedding"
                    )

                return [float(value) for value in embedding]

            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code

                # Повторяем только временные ошибки сервера
                # и ограничение частоты запросов.
                if status_code != 429 and status_code < 500:
                    raise

                last_error = exc

                logger.warning(
                    "Embedding API returned a temporary HTTP error (attempt %s, status %s)",
                    attempt,
                    response.status_code,
                )

            except httpx.RequestError as exc:
                last_error = exc

                logger.warning(
                    "Embedding API request failed (attempt %s, exception %s)",
                    attempt,
                    str(exc),
                )

            if attempt < self.MAX_RETRIES:
                await asyncio.sleep(self.RETRY_DELAY * attempt)

        raise RuntimeError(
            f"Не удалось получить embedding после "
            f"{self.MAX_RETRIES} попыток"
        ) from last_error

    async def get_embedding_size(self) -> int:
        embedding = await self.get_embedding(".", text_type="doc")
        return len(embedding)

    async def close(self) -> None:
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.close()


if __name__ == "__main__":
    from backend.core.config import agent_settings

    embedding_client = EmbeddingClient(
        api_key=agent_settings.YANDEX_API_KEY,
        folder_id=agent_settings.YANDEX_FOLDER_ID
    )

    async def main():
        embeddings = await embedding_client.get_embedding(
            text="При каких условиях возможен возврат?",
            text_type="query"
        )

        return embeddings


    embeddings = asyncio.run(main())

    print(embeddings)