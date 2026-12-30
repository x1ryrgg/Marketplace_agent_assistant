from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.tools.categories import CategoryRepository
from backend.agent.tools.tools import search_knowledge, build_search_products_tool, get_product_details


_categories: list | None = None


async def get_tools(db: AsyncSession):
    global _categories
    if _categories is None:
        _categories = await CategoryRepository(db).get_all()
    return [
        build_search_products_tool(_categories),
        get_product_details,
        search_knowledge,
    ]