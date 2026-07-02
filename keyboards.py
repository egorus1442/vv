"""Клавиатуры бота: главные меню и инлайн-управление корзиной."""

from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from db import BasketItem

BTN_MY_BASKET = "🧺 Моя корзина"
BTN_READY = "✅ Готово, всё скинул(а)"
BTN_UNREADY = "↩️ Отменить «Готово»"
BTN_HELP = "ℹ️ Как пользоваться"

BTN_ADMIN_FULL_BASKET = "🧺 Вся корзина"
BTN_ADMIN_WHO_READY = "👥 Кто готов"
BTN_ADMIN_FORMAT = "✅ Сформировать ссылку"
BTN_ADMIN_CLEAR = "🗑 Очистить корзину"
BTN_ADMIN_REMIND = "📢 Напомнить участникам"


def user_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_MY_BASKET)],
            [KeyboardButton(text=BTN_READY), KeyboardButton(text=BTN_UNREADY)],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
    )


def admin_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_ADMIN_FULL_BASKET), KeyboardButton(text=BTN_ADMIN_WHO_READY)],
            [KeyboardButton(text=BTN_ADMIN_FORMAT)],
            [KeyboardButton(text=BTN_ADMIN_REMIND), KeyboardButton(text=BTN_ADMIN_CLEAR)],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
    )


def basket_items_keyboard(items: list[BasketItem]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for item in items:
        qty_label = _format_qty(item.quantity)
        rows.append(
            [
                InlineKeyboardButton(text="➖", callback_data=f"item:dec:{item.id}"),
                InlineKeyboardButton(text=f"{qty_label} шт", callback_data="noop"),
                InlineKeyboardButton(text="➕", callback_data=f"item:inc:{item.id}"),
                InlineKeyboardButton(text="🗑", callback_data=f"item:del:{item.id}"),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_clear_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Да, очистить", callback_data="admin:clear:yes"),
                InlineKeyboardButton(text="Отмена", callback_data="admin:clear:no"),
            ]
        ]
    )


def _format_qty(quantity: float) -> str:
    if float(quantity).is_integer():
        return str(int(quantity))
    return f"{quantity:g}"
