from contextlib import asynccontextmanager
from redis import asyncio as aioredis

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from backend.agent.clients.model import create_llm_model
from backend.agent.tools.categories import CategoryRepository
from backend.agent.tools.registy import get_tools
from backend.api.views.authentification import router as auth_router
from backend.api.views.user import router as user_router
from backend.api.views.chat import router as chat_router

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

    async with async_session_maker() as db:
        tools = await get_tools(db=db)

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

            yield

    finally:
        await llm_model.root_async_client.close()
        await redis.aclose()

app = FastAPI(lifespan=lifespan)

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(chat_router)


@app.get("/ping")
async def ping():
    return JSONResponse(content={"response": "PONG"})