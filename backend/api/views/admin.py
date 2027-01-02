from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from qdrant_client.http.exceptions import UnexpectedResponse

from backend.agent.rag.dependencies import get_collection_by_name, create_collection
from backend.core.models import RAGCollection
from backend.agent.rag.repositories import QdrantRepository
from backend.core import UserChecker
from backend.core.database import get_db
from backend.core.logging_settings import logger
from backend.api.dependencies.vector_database import get_qdrant_repository
from backend.api.schemas.vector_database import (CollectionResponse, CollectionsResponse,
                                                 CollectionInfoResponse, PointResponse,
                                                 PointsResponse, AddPointResponse, ActiveCollectionRequest,
                                                 ActiveCollectionResponse,
                                                 AddPointsRequest, AddPointsResponse, DeletePointsResponse,
                                                 DeletePointsRequest, CreateCollectionRequest)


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


@router.get("/collections/{collection_name}", response_model=CollectionInfoResponse, status_code=status.HTTP_200_OK)
async def get_collection_info_view(
    collection_name: str,
    _: AdminUser,
    repository: QdrantRepository = Depends(get_qdrant_repository),
):
    try:
        info = await repository.get_collection_info(collection_name)
    except UnexpectedResponse:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Collection not found",
        )

    return CollectionInfoResponse(**info)


@router.get(
    "/collections/{collection_name}/points",
    response_model=PointsResponse,
    status_code=status.HTTP_200_OK,
)
async def get_points_view(
    collection_name: str,
    _: AdminUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: str | None = Query(default=None),
    repository: QdrantRepository = Depends(get_qdrant_repository),
):
    try:
        result = await repository.get_points(
            collection_name=collection_name,
            limit=limit,
            offset=offset,
        )
    except UnexpectedResponse:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Collection not found",
        )

    return PointsResponse(**result)


@router.post("/collections/{collection_name}/points", response_model=AddPointsResponse, status_code=status.HTTP_201_CREATED)
async def add_points_view(
    collection_name: str,
    points_in: AddPointsRequest,
    _: AdminUser,
    repository: QdrantRepository = Depends(get_qdrant_repository),
):
    try:
        points = await repository.add_points(
            chunks=[
                chunk.model_dump()
                for chunk in points_in.chunks
            ],
            collection_name=collection_name,
        )
    except UnexpectedResponse:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Collection not found",
        )

    return AddPointsResponse(
        added_count=len(points),
        point_ids=[point.id for point in points],
    )


@router.delete("/collections/{collection_name}/points", response_model=DeletePointsResponse, status_code=status.HTTP_200_OK)
async def delete_points_view(
    collection_name: str,
    points_in: DeletePointsRequest,
    _: AdminUser,
    repository: QdrantRepository = Depends(get_qdrant_repository),
):
    try:
        await repository.delete_points(
            point_ids=points_in.point_ids,
            collection_name=collection_name,
        )
    except UnexpectedResponse:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Collection not found",
        )

    return DeletePointsResponse(
        deleted_requested_count=len(points_in.point_ids),
    )


@router.patch("/active-collection", response_model=ActiveCollectionResponse, status_code=status.HTTP_200_OK)
async def set_active_collection_view(
    collection_in: ActiveCollectionRequest,
    _: AdminUser,
    db: AsyncSession = Depends(get_db),
    repository: QdrantRepository = Depends(get_qdrant_repository),
):
    collections = await repository.get_collections()

    if collection_in.collection_name not in collections:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Collection not found in Qdrant",
        )

    try:
        # Сбрасываем активность у всех коллекций
        await db.execute(
            update(RAGCollection).values(active=False)
        )

        # Ищем выбранную коллекцию в PostgreSQL
        result = await db.execute(
            select(RAGCollection).where(
                RAGCollection.collection_name == collection_in.collection_name
            )
        )
        collection = result.scalar_one_or_none()

        # Если коллекция ещё не зарегистрирована — создаём запись
        if collection is None:
            collection = RAGCollection(
                collection_name=collection_in.collection_name,
                active=True,
            )
            db.add(collection)
        else:
            collection.active = True

        await db.commit()

    except Exception:
        await db.rollback()
        raise

    return ActiveCollectionResponse(
        collection_name=collection_in.collection_name,
        active=True,
    )


@router.post("/create-collection", response_model=CollectionInfoResponse, status_code=status.HTTP_201_CREATED)
async def create_collection_view(
    collection_in: CreateCollectionRequest,
    _: AdminUser,
    db: AsyncSession = Depends(get_db),
    repository: QdrantRepository = Depends(get_qdrant_repository),
):
    collection_name = collection_in.collection_name.strip()

    if not collection_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Collection name cannot be empty",
        )

    # есть ли запись в PostgreSQL
    db_collection = await get_collection_by_name(
        collection_name=collection_name,
        db=db,
    )

    # 2. Проверяем наличие коллекции в Qdrant
    collections = await repository.get_collections()

    if collection_name in collections:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Collection already exists in Qdrant",
        )

    # создаём коллекцию в Qdrant
    try:
        await repository.create_collection(
            collection_name=collection_name,
            distance=collection_in.distance.capitalize(),
        )
    except Exception:
        logger.exception(f"Failed to create Qdrant collection: {collection_name}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create collection in Qdrant",
        )

    # регистрируем коллекцию в PostgreSQL, если записи ещё нет
    if db_collection is None:
        try:
            db_collection = await create_collection(collection_name=collection_name, db=db)

            db.add(db_collection)
            await db.commit()

        except Exception:
            await db.rollback()

            try:
                await repository.qdrant_client.delete_collection(
                    collection_name=collection_name,
                )
            except Exception:
                logger.exception(
                    "Failed to compensate Qdrant collection creation: %s",
                    collection_name,
                )

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Collection was created in Qdrant, but registration in database failed",
            )

    # 5. Получаем полную информацию о коллекции
    info = await repository.get_collection_info(
        collection_name=collection_name,
    )

    return CollectionInfoResponse(**info)