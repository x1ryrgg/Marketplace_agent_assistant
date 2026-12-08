from langchain_core.messages import SystemMessage

from backend.agent.clients.model import llm_model
from backend.agent.graph.sanitize import sanitize_messages
from backend.agent.graph.state import AgentState


SYSTEM_PROMPT = """
Ты AI-консультант интернет-магазина.

Помогай пользователям выбирать товары.

Если пользователь спрашивает о конкретных товарах,
используй доступные инструменты для поиска.

Не придумывай цены и характеристики.
Используй только информацию, полученную из инструментов.

Отвечай кратко и понятно.
"""


def make_assistant_node(tools: list):
    model_with_tools = llm_model.bind_tools(tools)

    async def assistant_node(state: AgentState) -> dict:
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            *sanitize_messages(state["messages"]),
        ]

        response = await model_with_tools.ainvoke(messages)

        return {
            "messages": [response]
        }

    return assistant_node