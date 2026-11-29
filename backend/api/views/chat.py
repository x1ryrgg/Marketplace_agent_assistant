from fastapi import APIRouter, Depends, HTTPException, status
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import func

from backend.agent.service import invoke_agent
from backend.api.crud.message import create_message
from backend.api.dependencies.chat import get_agent_graph
from backend.api.schemas.chat import (ConversationRequest, DetailConversationResponse,
                                      ConversationResponse, ConversationUpdateRequest, SendMessageResponse,
                                      SendMessageRequest, MessageResponse)
from backend.core.database import AsyncSession, get_db, async_session_maker
from backend.core import UserChecker
from backend.core.logging_settings import logger
from backend.core.models import User, MessageRole
from backend.api.crud.conversation import (create_conversation,
                                           get_user_conversations,
                                           get_all_conversations,
                                            get_conversation,
                                           delete_conversation,
                                           update_conversation)


router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation_view(
    conversation_in: ConversationRequest,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
):
    return await create_conversation(conversation_in=conversation_in, user_id=user.id, db=db)


@router.get("/all", response_model=list[ConversationResponse], status_code=status.HTTP_200_OK)
async def get_all_conversations_view(
        user: User = Depends(UserChecker(True)),
        db: AsyncSession = Depends(get_db),
):
    return await get_all_conversations(db=db)


@router.get("/", response_model=list[ConversationResponse], status_code=status.HTTP_200_OK)
async def get_user_conversations_view(
        user: User = Depends(UserChecker()),
        db: AsyncSession = Depends(get_db),
):
    return await get_user_conversations(user_id=user.id, db=db)


@router.get("/{conversation_id}", response_model=DetailConversationResponse, status_code=status.HTTP_200_OK)
async def get_conversation_view(
        conversation_id: int,
        user: User = Depends(UserChecker()),
        db: AsyncSession = Depends(get_db),
):
    return await get_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        db=db,
        is_admin=user.is_admin,
    )


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation_view(
    conversation_id: int,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
):
    await delete_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        db=db,
        is_admin=user.is_admin,
    )


@router.patch("/{conversation_id}", response_model=ConversationResponse, status_code=status.HTTP_200_OK)
async def update_conversation_view(
    conversation_id: int,
    conversation_in: ConversationUpdateRequest,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
):
    return await update_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        conversation_in=conversation_in,
        db=db,
        is_admin=user.is_admin,
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=SendMessageResponse,
    status_code=status.HTTP_200_OK,
)
async def send_message_view(
    conversation_id: int,
    message_in: SendMessageRequest,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
    graph: CompiledStateGraph = Depends(get_agent_graph),
):
    conversation = await get_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        db=db,
        is_admin=user.is_admin,
    )

    conversation.updated_at = func.now()

    await create_message(
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content=message_in.content,
        db=db,
    )

    try:
        assistant_content = await invoke_agent(
            graph=graph,
            conversation_id=conversation_id,
            message=message_in.content,
            session_factory=async_session_maker,
        )

    except Exception:
        logger.exception(
            "AI agent execution failed. conversation_id=%s",
            conversation_id,
        )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI agent is temporarily unavailable.",
        )

    assistant_message = await create_message(
        conversation_id=conversation_id,
        role=MessageRole.ASSISTANT,
        content=assistant_content,
        db=db,
    )

    return SendMessageResponse(
        conversation_id=conversation_id,
        message=MessageResponse.model_validate(assistant_message),
    )



