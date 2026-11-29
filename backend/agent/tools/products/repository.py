from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.core.models import Product


class ProductRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def search(
        self,
        category: str | None = None,
        brand: str | None = None,
        max_price: int | None = None,
    ) -> list[Product]:

        query = (
            select(Product)
            .options(
                selectinload(Product.category),
                selectinload(Product.features),
            )
        )

        if category:
            query = query.where(
                Product.category.has(name=category)
            )

        if brand:
            query = query.where(
                Product.brand.ilike(f"%{brand}%")
            )

        if max_price is not None:
            query = query.where(
                Product.price <= max_price
            )

        result = await self.db.execute(query)

        return list(result.scalars().all())

    async def get_by_id(self, product_id: int) -> Product | None:
        query = (
            select(Product)
            .options(
                selectinload(Product.category),
                selectinload(Product.features),
            )
            .where(Product.id == product_id)
        )

        result = await self.db.execute(query)

        return result.scalar_one_or_none()
