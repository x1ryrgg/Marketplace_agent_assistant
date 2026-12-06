from pydantic import BaseModel


class SearchProductsArgs(BaseModel):
    category: CategoryName | None = Field(None, description="Категория товара")
    brand: str | None = Field(None, description="Бренд")
    max_price: int | None = Field(None, description="Максимальная цена в рублях")