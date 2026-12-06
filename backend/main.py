from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from backend.agent.tools.categories import CategoryRepository
from backend.agent.tools.registy import build_search_products_tool, get_product_details
from backend.api.views.authentification import router as auth_router
from backend.api.views.user import router as user_router
from backend.api.views.chat import router as chat_router

from backend.agent.checkpointer import dsn
from backend.agent.graph.builder import build_graph
from backend.core.database import async_session_maker


# uvicorn main:app --reload - запуск приложения.
# netstat -ano | findstr :8000 - нахождение активных процессов
# taskkill /PID 7348 /F - завершение активных процессов
# docker exec -it redis-container redis-cli - запуск redis-cli

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with async_session_maker() as db:
        cats = await CategoryRepository(db).get_all()

    tools = [
        build_search_products_tool(cats),
        get_product_details
    ]

    async with AsyncPostgresSaver.from_conn_string(dsn) as checkpointer:
        await checkpointer.setup()

        graph = build_graph(checkpointer=checkpointer, tools=tools)
        # хранилище состояния экземпляра FastAPI. Через него другие части приложения смогут получить созданный граф
        app.state.agent_graph = graph

        yield

app = FastAPI(lifespan=lifespan)

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(chat_router)


@app.get("/ping")
async def ping():
    return JSONResponse(content={"response": "PONG"})