from langchain_openai import ChatOpenAI
from backend.core.config import agent_settings as settings


def create_llm_model() -> ChatOpenAI:
    return ChatOpenAI(
        model=f"gpt://{settings.YANDEX_FOLDER_ID}/yandexgpt/latest",
        api_key=settings.YANDEX_API_KEY,
        base_url="https://ai.api.cloud.yandex.net/v1",
        default_headers={
            "OpenAI-Project": settings.YANDEX_FOLDER_ID,
        },
        temperature=0,
        timeout=30,
        max_retries=3,
        streaming=True, # позволяет модели выдавать генерируемый текст частями
    )