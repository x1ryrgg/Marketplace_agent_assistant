import requests
import time

from backend.core.logging_settings import logger


class EmbeddingClient:
    MAX_RETRIES = 5
    RETRY_DELAY = 2
    TIMEOUT = 30

    API_URL = (
        "https://ai.api.cloud.yandex.net/foundationModels/v1/textEmbedding"
    )

    def __init__(self, api_key: str, folder_id: str):
        if not api_key or not api_key.strip():
            raise ValueError("API key не должен быть пустым")

        if not folder_id or not folder_id.strip():
            raise ValueError("Folder ID не должен быть пустым")

        self.api_key = api_key
        self.folder_id = folder_id

        self.doc_model_uri = f"emb://{folder_id}/text-search-doc/latest"
        self.query_model_uri = f"emb://{folder_id}/text-search-query/latest"

        self.session = requests.Session()

        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "x-folder-id": folder_id,
        })

    def get_embedding(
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

        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                response = self.session.post(
                    url=self.API_URL,
                    json=payload,
                    timeout=self.TIMEOUT,
                )

                if response.status_code == 200:
                    data = response.json()
                    return [float(value) for value in data["embedding"]]

                logger.warning(
                    "Embedding request failed",
                    attempt=attempt,
                    status_code=response.status_code,
                    response=response.text,
                )

            except requests.RequestException as exc:
                logger.warning(
                    "Embedding request error",
                    attempt=attempt,
                    error=str(exc),
                )

            if attempt < self.MAX_RETRIES:
                time.sleep(self.RETRY_DELAY)

        raise requests.RequestException(
            f"Embedding request failed after {self.MAX_RETRIES} attempts"
        )

    def get_embedding_size(self):
        payload = {
            "modelUri": self.doc_model_uri,
            "text": '.',
        }
        response = self.session.post(
            self.API_URL,
            json=payload,
        )

        embedding_model_size = len(response.json()["embedding"])

        return embedding_model_size

    def close(self):
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
