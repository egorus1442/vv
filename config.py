from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_id: int
    db_path: str
    mcp_url: str
    max_cart_items: int = 20
    max_item_quantity: int = 20


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    admin_id_raw = os.getenv("ADMIN_ID", "").strip()

    if not token:
        raise RuntimeError(
            "BOT_TOKEN не задан. Создайте файл .env на основе .env.example и укажите токен бота."
        )
    if not admin_id_raw:
        raise RuntimeError(
            "ADMIN_ID не задан. Создайте файл .env на основе .env.example и укажите Telegram ID администратора."
        )
    try:
        admin_id = int(admin_id_raw)
    except ValueError as exc:
        raise RuntimeError("ADMIN_ID должен быть числом (Telegram ID администратора).") from exc

    return Config(
        bot_token=token,
        admin_id=admin_id,
        db_path=os.getenv("DB_PATH", "vv_basket.db").strip() or "vv_basket.db",
        mcp_url=os.getenv("MCP_URL", "https://mcp001.vkusvill.ru/mcp").strip(),
    )
