from enum import Enum
from typing import Any, Optional, Annotated
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator, EmailStr, ConfigDict
from qdrant_client import models


class CollectionResponse(BaseModel):
    collection_name: str
    active: bool


class CollectionsResponse(BaseModel):
    collections: list[CollectionResponse]


class CollectionInfoResponse(BaseModel):
    name: str
    status: str
    optimizer_status: str
    points_count: int | None
    indexed_vectors_count: int | None
    segments_count: int
    config: dict[str, Any]
    payload_schema: dict[str, Any]


class PointResponse(BaseModel):
    id: int | str
    payload: dict[str, Any] | None = None


class PointsResponse(BaseModel):
    points: list[PointResponse]
    next_page_offset: int | str | None = None


class PointCreate(BaseModel):
    id: int | str
    text: str = Field(min_length=1)
    document_id: int | str
    category: str
    chunk_index: int = Field(ge=0)


class AddPointsRequest(BaseModel):
    chunks: list[PointCreate] = Field(min_length=1, max_length=500)


class AddPointsResponse(BaseModel):
    added_count: int
    point_ids: list[int | str]


class DeletePointsRequest(BaseModel):
    point_ids: list[int | str] = Field(min_length=1, max_length=500)


class DeletePointsResponse(BaseModel):
    deleted_requested_count: int


class AddPointResponse(BaseModel):
    id: str


class ActiveCollectionRequest(BaseModel):
    collection_name: str = Field(min_length=1, max_length=255)


class ActiveCollectionResponse(BaseModel):
    collection_name: str
    active: bool


class QdrantDistanceType(str, Enum):
    COSINE = "Cosine"
    EUCLID = "Euclid"
    DOT = "Dot"
    MANHATTAN = "Manhattan"


class CreateCollectionRequest(BaseModel):
    collection_name: str = Field(min_length=1, max_length=255)
    distance: QdrantDistanceType = Field(default=QdrantDistanceType.COSINE)