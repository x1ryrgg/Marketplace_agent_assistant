import uuid
from datetime import datetime
from typing import Optional, Annotated

from pydantic import BaseModel, Field, ConfigDict


class ConversationRequest(BaseModel):
    title: Annotated[str, Field(max_length=100)] | None = None


class ConversationUpdateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    user_id: int
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    created_at: datetime


class DetailConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    user_id: int
    created_at: datetime
    updated_at: datetime

    messages: list[MessageResponse] = Field(default_factory=list)


class SendMessageRequest(BaseModel):
    request_id: uuid.UUID
    content: str = Field(min_length=1)


class SendMessageResponse(BaseModel):
    conversation_id: int
    message: MessageResponse