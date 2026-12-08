from langchain_core.messages import AIMessage, ToolMessage

EMPTY_RESULT = "Инструмент не вернул данных."
MISSING_RESULT = "Результат инструмента недоступен."


def _has_content(content) -> bool:
    if isinstance(content, str):
        return bool(content.strip())
    return bool(content)


def sanitize_messages(messages: list) -> list:
    """Чинит историю для провайдера: пустые и потерянные результаты инструментов."""
    result: list = []
    pending: dict[str, str | None] = {}  # tool_call_id -> имя инструмента

    def flush() -> None:
        for call_id, name in pending.items():
            result.append(
                ToolMessage(content=MISSING_RESULT, tool_call_id=call_id, name=name)
            )
        pending.clear()

    for message in messages:
        if isinstance(message, ToolMessage):
            if message.tool_call_id not in pending:
                continue  # результат без вызова: выбрасываем
            pending.pop(message.tool_call_id)
            if not _has_content(message.content):
                message = message.model_copy(update={"content": EMPTY_RESULT})
            result.append(message)
            continue

        flush()
        result.append(message)
        if isinstance(message, AIMessage) and message.tool_calls:
            pending.update({c["id"]: c.get("name") for c in message.tool_calls})

    flush()
    return result