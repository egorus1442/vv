"""Меню и действия обычных пользователей: добавление товаров, своя корзина, «Готово»."""

from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message

import keyboards
import texts
from config import Config
from db import Storage
from vkusvill_client import VkusvillClient, VkusvillMCPError
from vv_links import find_product_links

logger = logging.getLogger(__name__)

router = Router(name="user")


@router.message(F.text == keyboards.BTN_MY_BASKET)
async def show_my_basket(message: Message, storage: Storage) -> None:
    items = await storage.get_user_items(message.from_user.id)
    text = texts.format_user_basket(items)
    if items:
        await message.answer(text, reply_markup=keyboards.basket_items_keyboard(items))
    else:
        await message.answer(text)


@router.message(F.text == keyboards.BTN_READY)
async def mark_ready(message: Message, storage: Storage, config: Config, bot: Bot) -> None:
    items = await storage.get_user_items(message.from_user.id)
    if not items:
        await message.answer(
            "Ты пока ничего не добавил(а) в корзину — сначала скинь ссылку на товар с vkusvill.ru."
        )
        return

    await storage.set_ready(message.from_user.id)
    await message.answer("Отлично, отметил(а) тебя как готового(ую)! Админ увидит это в списке. 👍")

    name = texts.display_name(
        message.from_user.username, message.from_user.full_name, message.from_user.id
    )
    if message.from_user.id != config.admin_id:
        try:
            await bot.send_message(config.admin_id, f"✅ {name} закончил(а) собирать корзину.")
        except Exception:
            logger.exception("Не удалось уведомить админа о готовности пользователя")


@router.message(F.text == keyboards.BTN_UNREADY)
async def unmark_ready(message: Message, storage: Storage) -> None:
    await storage.unset_ready(message.from_user.id)
    await message.answer("Ок, отметка «Готово» снята — можешь продолжать добавлять товары.")


@router.message(F.text)
async def handle_possible_links(message: Message, storage: Storage, vv_client: VkusvillClient) -> None:
    links = find_product_links(message.text or "")
    if not links:
        await message.answer(
            "Не нашёл ссылку на товар ВкусВилла в сообщении. Скинь ссылку вида "
            "https://vkusvill.ru/goods/..., чтобы добавить товар в корзину."
        )
        return

    await storage.ensure_user(
        message.from_user.id, message.from_user.username, message.from_user.full_name
    )

    added_lines: list[str] = []
    failed_lines: list[str] = []

    for link in links:
        try:
            product = await vv_client.get_product(link.product_id)
        except VkusvillMCPError as exc:
            failed_lines.append(f"• {link.url} — {exc}")
            continue

        if product is None:
            failed_lines.append(f"• {link.url} — не удалось найти товар по этой ссылке.")
            continue

        await storage.add_item(
            tg_id=message.from_user.id,
            product_id=product.id,
            xml_id=product.xml_id,
            name=product.name,
            price=product.price,
            url=product.url or link.url,
        )
        price_part = f" ({product.price:.0f}₽)" if product.price else ""
        added_lines.append(f"• {product.name}{price_part}")

    reply_parts: list[str] = []
    if added_lines:
        reply_parts.append("Добавил(а) в корзину:\n" + "\n".join(added_lines))
    if failed_lines:
        reply_parts.append("Не получилось добавить:\n" + "\n".join(failed_lines))

    await message.answer("\n\n".join(reply_parts))


@router.callback_query(F.data.startswith("item:"))
async def handle_item_action(callback: CallbackQuery, storage: Storage) -> None:
    _, action, item_id_raw = (callback.data or "").split(":")
    item_id = int(item_id_raw)

    item = await storage.get_item(item_id)
    if item is None or item.tg_id != callback.from_user.id:
        await callback.answer("Этот товар уже недоступен.", show_alert=True)
        return

    if action == "inc":
        await storage.update_quantity(item_id, +1)
    elif action == "dec":
        if item.quantity <= 1:
            await storage.delete_item(item_id)
        else:
            await storage.update_quantity(item_id, -1)
    elif action == "del":
        await storage.delete_item(item_id)

    items = await storage.get_user_items(callback.from_user.id)
    text = texts.format_user_basket(items)

    if items:
        await callback.message.edit_text(text, reply_markup=keyboards.basket_items_keyboard(items))
    else:
        await callback.message.edit_text(text)

    await callback.answer()


@router.callback_query(F.data == "noop")
async def handle_noop(callback: CallbackQuery) -> None:
    await callback.answer()
