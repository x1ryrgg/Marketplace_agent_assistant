from collections.abc import AsyncIterator

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from backend.agent.graph.state import AgentContext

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