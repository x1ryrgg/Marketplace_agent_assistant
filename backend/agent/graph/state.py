from typing import Annotated, TypedDict
from dataclasses import dataclass

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.agent.rag.services import RAGService


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


@dataclass
class AgentContext:
    session_factory: async_sessionmaker[AsyncSession]
    rag_service: RAGService