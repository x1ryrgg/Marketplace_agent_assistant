from backend.core.models import Base
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Boolean, Index, String, text


class RAGCollection(Base):
    __tablename__ = "rag_collections"

    id: Mapped[int] = mapped_column(primary_key=True)

    collection_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )

    active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    __table_args__ = (
        Index(
            "uq_rag_config_single_active",
            "active",
            unique=True,
            postgresql_where=text("active IS TRUE"),
        ),
    )