from typing import Generic, TypeVar

from pydantic import BaseModel


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Paginated list: ``total`` counts every row matching the filters, not just this page."""

    items: list[T]
    page: int
    page_size: int
    total: int
