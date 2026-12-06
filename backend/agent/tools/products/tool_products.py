from typing import Any

from langchain.tools import tool, ToolRuntime
from backend.agent.tools.products.repository import ProductRepository

from backend.agent.graph.state import AgentContext


@tool
async def search_products(
    category: str | None = None,
    brand: str | None = None,
    max_price: int | None = None,
    *,
    runtime: ToolRuntime[AgentContext]
) -> list[dict] | str:
    """
    Ищет товары в каталоге интернет-магазина по заданным критериям.

    Можно указать категорию товара, бренд и максимальную цену.
    Все параметры необязательны: если они не заданы, поиск выполняется
    по всему каталогу.

    Args:
        category: Категория товара, например headphones, telephone или keyboard.
        brand: Название бренда для фильтрации товаров.
        max_price: Максимальная цена товара в рублях.

    Returns:
        Список найденных товаров. Каждый товар содержит:
        id, name, brand, price, category, description.
        Если товары не найдены, возвращается пустой список.
    """

    async with runtime.context.session_factory() as db:
        repository = ProductRepository(db)

        products = await repository.search(
            category=category,
            brand=brand,
            max_price=max_price,
        )

        if not products:
            return {
                "found": False,
                "products": [],
                "message": "По заданным критериям товары не найдены.",
            }

        return [
            {
                "id": product.id,
                "name": product.name,
                "brand": product.brand,
                "price": float(product.price),
                "category": product.category.name,
                "description": product.description,
            }
            for product in products
        ]


@tool
async def get_product_details(
    product_id: int,
    *,
    runtime: ToolRuntime[AgentContext],
) -> dict | None:
    """
    Получает подробную информацию о конкретном товаре по его идентификатору.

    Используется, когда пользователю нужны дополнительные сведения
    о товаре, например его характеристики.

    Args:
        product_id: Уникальный идентификатор товара в каталоге.

    Returns:
        Словарь с информацией о товаре, содержащий id, name и features.
        Если товар с указанным идентификатором не найден, возвращается None.
    """

    async with runtime.context.session_factory() as db:
        repository = ProductRepository(db)

        product = await repository.get_by_id(product_id)

        if product is None:
            return {
                "found": False,
                "product_id": product_id,
                "message": "Товар не найден",
            }

        result = {
            "id": product.id,
            "name": product.name,
            "price": float(product.price),
            "features": [feature.name for feature in product.features]
        }

        return result


if __name__ == "__main__":
    from backend.core.database import AsyncSession, async_session_maker

    async def main():
        async with async_session_maker() as db:
            products = await search_products(db=db, brand="sony")
            print(products)

            details = await get_product_details(db=db, product_id=19)
            print(details)

    import asyncio

    asyncio.run(main())
