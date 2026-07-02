"""Разбор ссылок на товары ВкусВилл из текста сообщений."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

_URL_RE = re.compile(
    r"https?://(?:www\.)?vkusvill\.ru/goods/[^\s,;)\]]+",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedLink:
    url: str
    product_id: int


def find_product_links(text: str) -> list[ParsedLink]:
    """Находит в тексте ссылки на товары ВкусВилл и извлекает их числовой ID.

    Пример ссылки: https://vkusvill.ru/goods/banany-731/?utm_source=product_detail_share
    Числовой ID товара — последнее число в слаге после дефиса (731).
    """

    found: list[ParsedLink] = []
    seen_ids: set[int] = set()

    for match in _URL_RE.finditer(text or ""):
        url = match.group(0)
        product_id = _extract_product_id(url)
        if product_id is None or product_id in seen_ids:
            continue
        seen_ids.add(product_id)
        found.append(ParsedLink(url=url, product_id=product_id))

    return found


def _extract_product_id(url: str) -> int | None:
    try:
        path = urlparse(url).path
    except ValueError:
        return None

    slug = path.rstrip("/").split("/")[-1]
    if "-" not in slug:
        return None

    tail = slug.rsplit("-", 1)[-1]
    return int(tail) if tail.isdigit() else None
