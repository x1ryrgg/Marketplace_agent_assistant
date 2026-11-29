from backend.core.logging_settings import logger


def handle_tool_error(error: Exception) -> str:
    logger.error(
        "Ошибка при выполнении AI-инструмента",
        exc_info=(
            type(error),
            error,
            error.__traceback__,
        ),
    )

    return (
        "Не удалось выполнить операцию с каталогом товаров. "
        "Внутренняя ошибка сервиса. "
        "Не придумывай результат операции и сообщи "
        "пользователю, что информация временно недоступна."
    )