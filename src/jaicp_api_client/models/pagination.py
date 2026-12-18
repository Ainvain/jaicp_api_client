"""Модель пагинации списков платформы."""

from __future__ import annotations

from jaicp_api_client.models.base import ApiModel


class Pagination(ApiModel):
    """Параметры страницы в ответе списка."""

    page_num: int
    page_size: int
    total_count: int
