from fastapi import Request

from backend.agent.rag.repositories.qdrant import QdrantRepository


async def get_qdrant_repository(request: Request) -> QdrantRepository:
    return request.app.state.qdrant_repository