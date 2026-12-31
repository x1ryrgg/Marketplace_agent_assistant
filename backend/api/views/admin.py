from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.rag.repositories import QdrantRepository
from backend.core import UserChecker
from backend.core.database import get_db
from backend.api.schemas.vector_database import (CollectionResponse, CollectionsResponse,
                                                 CollectionInfoResponse, PointResponse,
                                                 PointsResponse, AddPointRequest,
                                                 AddPointResponse, ActiveCollectionRequest, ActiveCollectionResponse)


router = APIRouter(prefix="/admin/qdrant", tags=["Admin | Qdrant"])

AdminUser = Annotated[object, Depends(UserChecker(True))]


@router.get("/collections", response_model=CollectionsResponse, status_code=status.HTTP_200_OK)
async def get_collections_view(
    _: AdminUser,
    db: AsyncSession = Depends(get_db),
    repository: QdrantRepository = Depends(get_qdrant_repository),
):
    qdrant_collections = await repository.get_collections()

    result = await db.execute(
        select(RAGCollection.collection_name, RAGCollection.active)
    )
    registered_collections = {
        name: active for name, active in result.all()
    }

    collections = [
        CollectionResponse(
            collection_name=name,
            active=registered_collections.get(name, False),
        )
        for name in qdrant_collections
    ]

    return CollectionsResponse(collections=collections)