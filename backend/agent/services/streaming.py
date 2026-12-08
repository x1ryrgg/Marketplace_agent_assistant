import json
from collections.abc import AsyncIterator

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from backend.agent.graph.state import AgentContext
from backend.agent.constants import STREAM_KEY


async def stream_agent(
    graph: CompiledStateGraph,
    conversation_id: int,
    request_id: int,
    message: str,
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[str]:

    config: RunnableConfig = {
        "configurable": {
            "thread_id": str(conversation_id),
        },
        "recursion_limit": 10,
    }

    async for chunk, metadata in graph.astream(
        {
            "messages": [
                HumanMessage(
                    id=str(request_id),
                    content=message
                ),
            ],
        },
        config=config,
        context=AgentContext(
            session_factory=session_factory,
        ),
        stream_mode="messages",
    ):
        # Нас интересует только узел assistant.
        if metadata.get("langgraph_node") != "assistant":
            continue

        # Извлекаем текст из очередного фрагмента.
        content = chunk.content

        if isinstance(content, str):
            if content:
                yield content

        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    text = block.get("text", "")

                    if text:
                        yield text


def sse_event(event: str, data: dict) -> str:
    return (
        f"event: {event}\n"
        f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    )


async def read_stream(redis, chat_request_id: int, last_id: str = "0") -> AsyncIterator[str]:
    key = STREAM_KEY.format(chat_request_id)
    idle = 0
    while True:
        response = await redis.xread({key: last_id}, block=15_000, count=100)
        if not response:
            idle += 15
            if idle >= 150:  # воркер молчит дольше таймаута генерации
                yield sse_event("error", {"detail": "Generation timed out."})
                return
            yield ": ping\n\n"
            continue
        idle = 0
        for _, entries in response:
            for entry_id, fields in entries:
                last_id = entry_id
                yield f"id: {entry_id}\nevent: {fields['event']}\ndata: {fields['data']}\n\n"
                if fields["event"] in ("done", "error"):
                    return