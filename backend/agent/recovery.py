from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.core.models import ChatRequest, ChatRequestStatus
from backend.core.models import MessageRole
from backend.agent.graph.state import AgentContext
from backend.core.database import async_session_maker, engine

from backend.api.crud.chat_requst import claim_expired_chat_request, finish_chat_request
from backend.agent.locks import (
    acquire_conversation_lock,
    release_conversation_lock,
)


def extract_message_text(message: AIMessage) -> str:
    content = message.content

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        return "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )

    return ""


async def recover_chat_request(
    chat_request_id: int,
    graph: CompiledStateGraph,
) -> bool:
    """
    Восстанавливает зависший запрос к AI-агенту.

    Функция предназначена для обработки ChatRequest, которые остались
    в статусе PROCESSING после аварийного прерывания обработки.

    Возможные причины:
    - Обрыв соединения между клиентом и сервером.
    - Аварийное завершение или перезапуск сервера.
    - Сбой Celery worker или другого процесса обработки.
    - Ошибка во время выполнения LangGraph.
    - Успешная генерация ответа агентом, после которой результат
      не успел сохраниться в БД.

    Алгоритм восстановления:
    1. Проверяет существование запроса и его статус.
    2. Получает advisory lock для диалога, чтобы исключить
       параллельное восстановление или обработку того же диалога.
    3. Пытается атомарно захватить просроченный запрос через lease
       (processing_until).
    4. Получает checkpoint LangGraph по thread_id диалога.
    5. Проверяет состояние графа и при необходимости продолжает
       выполнение с сохранённого состояния.
    6. Извлекает итоговый ответ агента и сохраняет его в БД.
    7. Завершает ChatRequest и освобождает advisory lock.

    Args:
        chat_request_id: Внутренний ID записи ChatRequest в БД.
        graph: Скомпилированный LangGraph с настроенным checkpointer.

    Returns:
        True, если запрос успешно восстановлен и завершён.
        False, если восстановление не требуется или не удалось
        захватить запрос для обработки.

    Raises:
        Исключения при ошибках доступа к БД, работы с checkpoint
        или выполнения LangGraph.
    """

    # 1. Получаем данные запроса.
    async with async_session_maker() as db:
        result = await db.execute(
            select(ChatRequest)
            .options(selectinload(ChatRequest.user_message))
            .where(ChatRequest.id == chat_request_id)
        )
        chat_request = result.scalar_one_or_none()

        if chat_request is None or chat_request.status != ChatRequestStatus.PROCESSING:
            return False

        conversation_id = chat_request.conversation_id
        message_content = chat_request.user_message.content

    # 2. Получаем advisory lock.
    connection = await acquire_conversation_lock(
        engine=engine,
        conversation_id=conversation_id,
    )

    if connection is None:
        return False

    try:
        # 3. Забираем просроченный запрос.
        async with async_session_maker() as db:
            claimed = await claim_expired_chat_request(
                chat_request_id=chat_request_id,
                db=db,
            )

        if not claimed:
            return False

        config = {
            "configurable": {
                "thread_id": str(conversation_id),
            },
            "recursion_limit": 10,
        }

        context = AgentContext(
            session_factory=async_session_maker,
        )

        # 4. Получаем checkpoint.
        snapshot = await graph.aget_state(config)
        messages = (snapshot.values or {}).get("messages", [])

        # Ищем сообщение нашего запроса.
        request_index = next(
            (
                index
                for index, message in enumerate(messages)
                if str(message.id) == str(chat_request_id)
            ),
            None,
        )

        # 5. Выбираем сценарий восстановления.
        if request_index is None:
            # Сообщения нет в checkpoint.
            await graph.ainvoke(
                {
                    "messages": [
                        HumanMessage(
                            id=str(chat_request_id),
                            content=message_content,
                        )
                    ]
                },
                config=config,
                context=context,
            )

        elif snapshot.next:
            # Граф остановился до завершения.
            await graph.ainvoke(
                None,
                config=config,
                context=context,
            )

        # 6. Повторно читаем checkpoint.
        # Не используем результат ainvoke как источник истины.
        snapshot = await graph.aget_state(config)
        messages = (snapshot.values or {}).get("messages", [])

        request_index = next(
            (
                index
                for index, message in enumerate(messages)
                if str(message.id) == str(chat_request_id)
            ),
            None,
        )

        if request_index is None:
            raise RuntimeError(
                f"Request {chat_request_id} not found in checkpoint"
            )

        if snapshot.next:
            raise RuntimeError(
                f"Graph did not finish recovery for request {chat_request_id}"
            )

        # 7. Ищем финальный ответ только в пределах нашего запроса.
        assistant_message = None

        for message in messages[request_index + 1:]:
            # Следующее пользовательское сообщение означает,
            # что начался уже другой запрос.
            if isinstance(message, HumanMessage):
                break

            if (
                isinstance(message, AIMessage)
                and not message.tool_calls
                and extract_message_text(message)
            ):
                assistant_message = message

        if assistant_message is None:
            raise RuntimeError(
                f"Final AI response not found for request {chat_request_id}"
            )

        response_text = extract_message_text(assistant_message)

        # 8. Сохраняем ответ и завершаем запрос.
        async with async_session_maker() as db:
            await finish_chat_request(
                chat_request_id=chat_request_id,
                content=response_text,
                db=db,
            )

        return True

    finally:
        await release_conversation_lock(
            connection=connection,
            conversation_id=conversation_id,
        )



if __name__ == "__main__":
    import asyncio
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from backend.agent.checkpointer import dsn
    from backend.agent.graph.builder import build_graph

    async def main():
        async with AsyncPostgresSaver.from_conn_string(dsn) as checkpointer:
            graph = build_graph(checkpointer=checkpointer)

            recovered = await recover_chat_request(
                chat_request_id=13,
                graph=graph,
            )

            print("RECOVERED:", recovered)

    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)