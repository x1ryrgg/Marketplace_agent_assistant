from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph.state import CompiledStateGraph

from backend.core.config import agent_settings



dsn = agent_settings.DATABASE_LANGGRAPH_URL


async def migrate_checkpointer():
    """ Инициализация таблиц для графа """
    async with AsyncPostgresSaver.from_conn_string(dsn) as checkpointer:
        await checkpointer.setup()


async def inspect_graph_checkpoint(
    graph: CompiledStateGraph,
    conversation_id: int,
) -> None:
    config = {
        "configurable": {
            "thread_id": str(conversation_id),
        }
    }

    snapshot = await graph.aget_state(config)

    print("NEXT:", snapshot.next)
    print("STEP:", snapshot.metadata.get("step") if snapshot.metadata else None)

    messages = snapshot.values.get("messages", [])

    for index, message in enumerate(messages):
        print(
            f"{index}:",
            type(message).__name__,
            "id:", message.id,
            "content:", str(message.content)[:150],
            "tool_calls:", getattr(message, "tool_calls", None),
        )

    for task in snapshot.tasks:
        if task.error:
            print("TASK ERROR:", task.name, task.error)


if __name__ == "__main__":
    import asyncio
    from backend.agent.graph.builder import build_graph

    async def main():
        async with AsyncPostgresSaver.from_conn_string(dsn) as checkpointer:
            # При необходимости вызовите setup() один раз:
            # await checkpointer.setup()

            graph = build_graph(checkpointer=checkpointer)

            # Выполните инспекцию внутри того же контекста
            await inspect_graph_checkpoint(graph=graph, conversation_id=4)

    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)