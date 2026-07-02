"""Клиент к официальному MCP-серверу ВкусВилл (https://mcp001.vkusvill.ru/mcp).

Сервер позволяет искать товары, получать их детали и генерировать
публичную ссылку на корзину (share_basket) без авторизации по телефону/SMS.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

logger = logging.getLogger(__name__)


class VkusvillMCPError(RuntimeError):
    """Ошибка обращения к MCP-серверу ВкусВилл."""


@dataclass(frozen=True)
class Product:
    id: str
    xml_id: str
    name: str
    price: float
    url: str | None = None


class VkusvillClient:
    def __init__(self, mcp_url: str) -> None:
        self._mcp_url = mcp_url

    async def get_product(self, product_id: int) -> Product | None:
        payload = await self._call_tool("vkusvill_product_details", {"id": product_id})
        item = self._unwrap_single(payload)
        if not isinstance(item, dict):
            return None

        raw_id = item.get("id") or item.get("product_id") or product_id
        xml_id = str(item.get("xml_id") or raw_id)
        name = str(item.get("name") or item.get("title") or f"Товар #{product_id}")
        price = self._extract_price(item)

        url = item.get("url")
        if isinstance(url, str) and url.startswith("/"):
            url = f"https://vkusvill.ru{url}"
        elif not isinstance(url, str):
            url = None

        return Product(id=str(raw_id), xml_id=xml_id, name=name, price=price, url=url)

    async def create_cart_link(self, items: list[tuple[str, float]]) -> str | None:
        products: list[dict[str, Any]] = []
        for xml_id, quantity in items:
            xid = self._to_int(xml_id)
            if xid is None:
                continue
            products.append({"xml_id": xid, "q": quantity})

        if not products:
            raise VkusvillMCPError("Нет ни одного корректного товара для формирования ссылки.")

        payload = await self._call_tool("vkusvill_cart_link_create", {"products": products})
        link = self._extract_url(payload)
        if not link:
            raise VkusvillMCPError(
                "MCP-сервер ВкусВилл не вернул ссылку на корзину. Попробуйте ещё раз позже."
            )
        return link

    async def _call_tool(self, tool: str, arguments: dict[str, Any]) -> Any:
        try:
            async with streamable_http_client(self._mcp_url) as streams:
                read_stream, write_stream = streams[0], streams[1]
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    result = await session.call_tool(tool, arguments)
        except VkusvillMCPError:
            raise
        except Exception as exc:  # noqa: BLE001 - сеть/протокол MCP непредсказуемы
            logger.exception("Ошибка вызова MCP tool %s", tool)
            raise VkusvillMCPError(f"Не удалось связаться с сервером ВкусВилл: {exc}") from exc

        if getattr(result, "isError", False):
            raise VkusvillMCPError(self._error_text(result) or "MCP-сервер вернул ошибку.")

        return self._extract_payload(result)

    @staticmethod
    def _error_text(tool_result: Any) -> str | None:
        content = getattr(tool_result, "content", None) or []
        texts = [t for t in (getattr(item, "text", None) for item in content) if t]
        return "\n".join(texts) if texts else None

    @staticmethod
    def _extract_payload(tool_result: Any) -> Any:
        structured = getattr(tool_result, "structuredContent", None)
        if structured:
            return structured

        content = getattr(tool_result, "content", None) or []
        texts = [t for t in (getattr(item, "text", None) for item in content) if t]
        if not texts:
            return {}

        merged = "\n".join(texts).strip()
        try:
            payload: Any = json.loads(merged)
        except json.JSONDecodeError:
            return merged

        if isinstance(payload, dict) and payload.get("ok") is True and "data" in payload:
            return payload["data"]
        return payload

    @staticmethod
    def _unwrap_single(payload: Any) -> Any:
        if isinstance(payload, dict):
            nested = payload.get("data")
            if isinstance(nested, dict):
                return nested
            item = payload.get("item") or payload.get("product")
            if isinstance(item, dict):
                return item
        return payload

    @staticmethod
    def _extract_price(item: dict[str, Any]) -> float:
        price_raw = item.get("price") or item.get("final_price") or item.get("sale_price") or 0
        if isinstance(price_raw, dict):
            price_raw = (
                price_raw.get("current")
                or price_raw.get("sale")
                or price_raw.get("value")
                or 0
            )
        return VkusvillClient._to_float(price_raw)

    @staticmethod
    def _extract_url(payload: Any) -> str | None:
        if isinstance(payload, str) and payload.startswith("http"):
            return payload

        if isinstance(payload, dict):
            for key in ("url", "cart_url", "link"):
                value = payload.get(key)
                if isinstance(value, str) and value.startswith("http"):
                    return value
            nested = payload.get("data")
            if isinstance(nested, dict):
                nested_url = VkusvillClient._extract_url(nested)
                if nested_url:
                    return nested_url

        text_blob = json.dumps(payload, ensure_ascii=False)
        match = re.search(r"https?://[^\s\"']+", text_blob)
        return match.group(0) if match else None

    @staticmethod
    def _to_float(value: Any) -> float:
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            cleaned = re.sub(r"[^\d.]+", "", value.replace(",", "."))
            try:
                return float(cleaned)
            except ValueError:
                return 0.0
        return 0.0

    @staticmethod
    def _to_int(value: Any) -> int | None:
        try:
            return int(str(value).strip())
        except (TypeError, ValueError):
            return None
