from redis import Redis
from fastapi import Request, HTTPException, status

from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Conversation, User


def get_agent_graph(request: Request) -> CompiledStateGraph:
    return request.app.state.agent_graph


def get_redis(request: Request) -> Redis:
    return request.app.state.redis


async def check_count_user_conversations(user_id: int, db: AsyncSession, limit = 5) -> None:
    await db.execute(
        select(User.id)
        .where(User.id == user_id)
        .with_for_update()
    )

    query = await db.execute(
        select(func.count())
        .select_from(Conversation)
        .where(Conversation.user_id == user_id)
    )

    count_conversations = query.scalar_one()

    if count_conversations >= limit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Limit is {limit} conversations."
        )