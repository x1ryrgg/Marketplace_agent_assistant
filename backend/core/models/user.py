import uuid
from datetime import datetime
from random import choices
from typing import TYPE_CHECKING, Optional, List

from sqlalchemy import Column, Integer, String, DateTime, CheckConstraint, Enum as SQLEnum
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.sql import func
from sqlalchemy.sql.schema import ForeignKey
from sqlalchemy.sql.sqltypes import Float, Boolean
from .base import Base

if TYPE_CHECKING:
    from backend.core.models import Conversation


class User(Base):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(
        String(50), unique=True, index=True, nullable=False
    )
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    password: Mapped[str] = mapped_column(String, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="user",
        cascade="all, delete, delete-orphan",
        order_by="Conversation.created_at",
    )

    UNIQUE_FIELDS = ["username", "email"]

    def __str__(self):
        return f"[{self.__class__.__name__} table] - {self.username} | {self.email}"

    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', is_admin='{self.is_admin}')>"
