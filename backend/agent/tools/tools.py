from typing import Any, Literal

from langchain.tools import tool, ToolRuntime
from backend.agent.tools.products import ProductRepository

from backend.agent.graph.state import AgentContext
from backend.core.models import Category



@tool(
    description=(
        "Ищет информацию во внутренней базе знаний магазина. "
        "Используй этот инструмент для вопросов о доставке, оплате, "
        "возврате, гарантии, поддержке и правилах магазина. "
        "Не используй его для поиска товаров, цен и характеристик. "
        "Если информация не найдена, не придумывай ответ."
    )
)
async def search_knowledge(
    query: str,
    *,
    runtime: ToolRuntime[AgentContext],
) -> dict:
    """Ищет релевантную информацию во внутренней базе знаний."""

    return await runtime.context.rag_service.ask(query=query)


def build_search_products_tool(categories: list[Category]):
    names = tuple(category.name for category in categories)
    CategoryName = Literal[names]  # Literal["tv", "headphones", ...]
    help_text = "; ".join(names)

    @tool(description=(
        "Ищет товары в каталоге по категории, бренду и максимальной цене. "
        "Все параметры необязательны. "
        "category: категория товара; brand: бренд; max_price: максимальная цена в рублях. "
        f"Доступные категории: {help_text}."
    ))
    async def search_products(
        category: CategoryName | None = None,
        brand: str | None = None,
        max_price: int | None = None,
        *,
        runtime: ToolRuntime[AgentContext],
    ) -> dict:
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

            return {
                "found": True,
                "products": [
                    {
                        "id": product.id,
                        "name": product.name,
                        "brand": product.brand,
                        "price": float(product.price),
                        "category": product.category.name,
                        "description": product.description,
                    }
                    for product in products
                ],
            }

    return search_products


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
            "found": True,
            "id": product.id,
            "name": product.name,
            "price": float(product.price),
            "features": [feature.name for feature in product.features]
        }

        return result
