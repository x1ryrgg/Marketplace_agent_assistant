from langchain_openai import ChatOpenAI
from langgraph.errors import GraphRecursionError
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import ToolNode, tools_condition

from backend.agent.graph.state import AgentState, AgentContext
from backend.agent.graph.nodes import make_assistant_node
from backend.agent.graph.exceptions import handle_tool_error
from backend.agent.checkpointer import AsyncPostgresSaver, dsn

from backend.core.database import async_session_maker
from backend.core.logging_settings import logger


def build_graph(
    checkpointer: AsyncPostgresSaver,
    tools: list,
    llm_model: ChatOpenAI
):
    graph_builder = StateGraph(state_schema=AgentState, context_schema=AgentContext)

    graph_builder.add_node("assistant", make_assistant_node(tools=tools, llm_model=llm_model))

    graph_builder.add_node("tools",
        ToolNode(
            tools=tools,
            handle_tool_errors=handle_tool_error # True: при ошибке создает сообщение в граф для нормального вывода
                 )
    )

    graph_builder.add_edge(START, "assistant")

    graph_builder.add_conditional_edges("assistant", tools_condition)

    graph_builder.add_edge("tools","assistant")

    return graph_builder.compile(checkpointer=checkpointer)