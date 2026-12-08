from langchain_core.messages import RemoveMessage
from langgraph.graph.state import CompiledStateGraph


async def rollback_request(
    graph: CompiledStateGraph,
    conversation_id: int,
    request_id: int,
) -> bool:
    """Удаляет из треда сообщение запроса и всё, что добавилось после него """
    thread_id = str(conversation_id)
    config = {"configurable": {"thread_id": thread_id}}

    snapshot = await graph.aget_state(config)
    messages = (snapshot.values or {}).get("messages", [])

    start = next(
        (i for i, m in enumerate(messages) if str(m.id) == str(request_id)),
        None,
    )
    if start is None:
        return False

    if start == 0:
        # Запрос был первым в треде: проще удалить тред целиком.
        await graph.checkpointer.adelete_thread(thread_id)
        return True

    await graph.aupdate_state(
        config,
        {"messages": [RemoveMessage(id=m.id) for m in messages[start:] if m.id]},
        as_node="assistant",
    )
    return True