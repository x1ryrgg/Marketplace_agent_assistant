from contextlib import asynccontextmanager
from redis import asyncio as aioredis

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from qdrant_client import AsyncQdrantClient

from backend.agent.clients.model import create_llm_model
from backend.agent.rag.clients import EmbeddingClient
from backend.agent.rag.dependencies import get_active_collection_name
from backend.agent.rag.repositories import QdrantRepository
from backend.agent.tools.categories import CategoryRepository
from backend.agent.tools.registy import get_tools
from backend.api.views.authentification import router as auth_router
from backend.api.views.user import router as user_router
from backend.api.views.chat import router as chat_router
from backend.api.views.admin import router as admin_router

from backend.agent.checkpointer import dsn
from backend.agent.graph.builder import build_graph
from backend.core.database import async_session_maker
from backend.core.config import agent_settings

from backend.core.celery_app import app as celery_app # не убирать, так задачи видны для app


# uvicorn main:app --reload - запуск приложения.
# netstat -ano | findstr :8000 - нахождение активных процессов
# taskkill /PID 7348 /F - завершение активных процессов
# docker exec -it redis-container redis-cli - запуск redis-cli

@asynccontextmanager
async def lifespan(app: FastAPI):
    redis = aioredis.from_url(agent_settings.REDIS_STREAMS_URL, decode_responses=True)

    qdrant_client = AsyncQdrantClient(url=agent_settings.QDRANT_DB_URL)

    embedding_client = EmbeddingClient(
        api_key=agent_settings.YANDEX_API_KEY,
        folder_id=agent_settings.YANDEX_FOLDER_ID
    )

    async with async_session_maker() as db:
        tools = await get_tools(db=db)
        vector_db_name = await get_active_collection_name(db=db)

    llm_model = create_llm_model()

    try:
        async with AsyncPostgresSaver.from_conn_string(dsn) as checkpointer:
            await checkpointer.setup()

            graph = build_graph(
                checkpointer=checkpointer,
                tools=tools,
                llm_model=llm_model,
            )

            app.state.agent_graph = graph
            app.state.redis = redis

            app.state.qdrant_repository = QdrantRepository(
                qdrant_client=qdrant_client,
                embedding_client=embedding_client,
                collection_name=vector_db_name
            )

            yield

    finally:
        await embedding_client.close()
        await qdrant_client.close()
        await llm_model.root_async_client.close()
        await redis.aclose()

app = FastAPI(lifespan=lifespan)

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(chat_router)
app.include_router(admin_router)


@app.get("/ping")
async def ping():
    return JSONResponse(content={"response": "PONG"})