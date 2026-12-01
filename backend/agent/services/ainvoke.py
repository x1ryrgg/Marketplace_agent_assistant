from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from backend.agent.graph.state import AgentContext


async def invoke_agent(
    graph: CompiledStateGraph,
    conversation_id: int,
    message: str,
    session_factory: async_sessionmaker[AsyncSession]
):
    config: RunnableConfig = {
        "configurable": {
            "thread_id": str(conversation_id),
        },
        "recursion_limit": 10,
    }

    result = await graph.ainvoke(
        {
            "messages": [
                HumanMessage(content=message),
            ],
        },
        config=config,
        context=AgentContext(
            session_factory=session_factory,
        ),
    )

    return result["messages"][-1].content