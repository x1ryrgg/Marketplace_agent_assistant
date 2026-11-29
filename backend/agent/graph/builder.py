from langgraph.errors import GraphRecursionError
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import InMemorySaver

from backend.agent.graph.state import AgentState, AgentContext
from backend.agent.graph.nodes import assistant_node
from backend.agent.tools.registy import TOOLS
from backend.agent.graph.exceptions import handle_tool_error
from backend.agent.checkpointer import AsyncPostgresSaver, dsn

from backend.core.database import async_session_maker
from backend.core.logging_settings import logger


def build_graph(checkpointer):
    graph_builder = StateGraph(
        state_schema=AgentState,
        context_schema=AgentContext
    )

    graph_builder.add_node(
        "assistant",
        assistant_node,
    )

    graph_builder.add_node(
        "tools",
        ToolNode(
            tools=TOOLS,
            handle_tool_errors=handle_tool_error # True: при ошибке создает сообщение в граф для нормального вывода
                 ),
    )

    graph_builder.add_edge(
        START,
        "assistant",
    )

    graph_builder.add_conditional_edges(
        "assistant",
        tools_condition
    )

    graph_builder.add_edge(
        "tools",
        "assistant"
    )

    return graph_builder.compile(
        checkpointer=checkpointer,
    )


if __name__ == "__main__":
    async def main():
        async with AsyncPostgresSaver.from_conn_string(dsn) as checkpointer:
            graph = build_graph(checkpointer=checkpointer)

            context = AgentContext(
                session_factory=async_session_maker,
            )

            config = {
                "configurable": {
                    "thread_id": "user_1_chat_1",
                },
                "recursion_limit": 10 # техническая защита от чрезмерного выполнения графа.
            }

            content = "Найди клавиатуры до 20000 рублей и расскажи подробнее о найденных моделях"

            first_message = HumanMessage(content="Найди телефоны до 70000 рублей")
            second_message = HumanMessage(content="Дай полную информацию по этим позициям")

            message = HumanMessage(content="")

            try:
                # result = await graph.ainvoke(
                #     input={"messages": [first_message]},
                #     context=context,
                #     config=config,
                #     )
                #
                # for message in result["messages"]:
                #     print(f"\n{message.type}:")
                #     print(message.content)
                #
                #     if getattr(message, "tool_calls", None):
                #         print("Tool calls:", message.tool_calls)
                #
                # result = await graph.ainvoke(
                #     input={"messages": [second_message]},
                #     context=context,
                #     config=config,
                # )
                #
                # for message in result["messages"]:
                #     print(f"\n{message.type}:")
                #     print(message.content)
                #
                #     if getattr(message, "tool_calls", None):
                #         print("Tool calls:", message.tool_calls)

                snapshot = await graph.aget_state(config)

                print("\nСохранённое состояние:")
                print(snapshot.values)

                print("\nСледующий узел:")
                print(snapshot.next)
            except GraphRecursionError:
                logger.exception(
                    "AI-агент превысил лимит шагов выполнения"
                )
                raise
            except Exception:
                logger.exception(f"Ошибка при выполнении AI-агента")
                raise


    import asyncio

    asyncio.run(
        main(),
        loop_factory=asyncio.SelectorEventLoop
    )