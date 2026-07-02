"""Меню и действия администратора: просмотр корзины, формирование ссылки."""

from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message

import keyboards
import texts
from config import Config
from db import Storage
from vkusvill_client import VkusvillClient, VkusvillMCPError

logger = logging.getLogger(__name__)


def build_router(admin_id: int) -> Router:
    """Собирает роутер админских хендлеров, ограниченный конкретным Telegram ID."""

    router = Router(name="admin")
    router.message.filter(F.from_user.id == admin_id)
    router.callback_query.filter(F.from_user.id == admin_id)

    @router.message(F.text == keyboards.BTN_ADMIN_FULL_BASKET)
    async def full_basket(message: Message, storage: Storage) -> None:
        items = await storage.get_all_items()
        ready_ids = await storage.get_ready_tg_ids()
        await message.answer(texts.format_admin_full_basket(items, ready_ids))

    @router.message(F.text == keyboards.BTN_ADMIN_WHO_READY)
    async def who_ready(message: Message, storage: Storage) -> None:
        items = await storage.get_all_items()
        ready_ids = await storage.get_ready_tg_ids()
        await message.answer(texts.format_who_is_ready(items, ready_ids))

    @router.message(F.text == keyboards.BTN_ADMIN_REMIND)
    async def remind(message: Message, storage: Storage, bot: Bot, config: Config) -> None:
        user_ids = await storage.get_all_user_ids()
        sent = 0
        for uid in user_ids:
            if uid == config.admin_id:
                continue
            try:
                await bot.send_message(
                    uid,
                    "🔔 Напоминание: если собираешься заказывать вместе со всеми — скинь боту "
                    "ссылки на товары с vkusvill.ru и нажми «Готово».",
                )
                sent += 1
            except Exception:
                logger.exception("Не удалось отправить напоминание пользователю %s", uid)
        await message.answer(f"Напоминание отправлено {sent} участникам.")

    @router.message(F.text == keyboards.BTN_ADMIN_CLEAR)
    async def clear_basket_confirm(message: Message) -> None:
        await message.answer(
            "Точно очистить всю корзину без формирования ссылки?",
            reply_markup=keyboards.confirm_clear_keyboard(),
        )

    @router.message(F.text == keyboards.BTN_ADMIN_FORMAT)
    async def format_basket(
        message: Message,
        storage: Storage,
        vv_client: VkusvillClient,
        bot: Bot,
        config: Config,
    ) -> None:
        items = await storage.get_all_items()
        if not items:
            await message.answer("Корзина пуста, нечего формировать.")
            return

        aggregated: dict[str, float] = {}
        for item in items:
            aggregated[item.xml_id] = aggregated.get(item.xml_id, 0) + item.quantity

        if len(aggregated) > config.max_cart_items:
            await message.answer(
                f"⚠️ В корзине {len(aggregated)} разных товаров, а ВкусВилл поддерживает "
                f"максимум {config.max_cart_items} позиций в одной ссылке. Уберите часть товаров "
                "или сформируйте несколько ссылок отдельно."
            )
            return

        await message.answer("Формирую ссылку на корзину ВкусВилл, подождите…")

        try:
            link = await vv_client.create_cart_link(list(aggregated.items()))
        except VkusvillMCPError as exc:
            await message.answer(f"Не удалось сформировать ссылку: {exc}")
            return

        ready_ids = await storage.get_ready_tg_ids()
        summary = texts.format_admin_full_basket(items, ready_ids)
        await message.answer(
            f"{summary}\n\n✅ Ссылка на корзину ВкусВилл:\n{link}\n\n"
            "Открой её на телефоне, где ты авторизован(а) в ВкусВилле, и оформи заказ вручную."
        )

        participant_ids = {item.tg_id for item in items if item.tg_id != config.admin_id}
        for uid in participant_ids:
            try:
                await bot.send_message(
                    uid, "🛒 Корзина сформирована и передана администратору — заказ скоро оформят!"
                )
            except Exception:
                logger.exception("Не удалось уведомить участника %s о формировании корзины", uid)

        await storage.clear_basket()

    @router.callback_query(F.data.in_({"admin:clear:yes", "admin:clear:no"}))
    async def clear_basket_callback(callback: CallbackQuery, storage: Storage) -> None:
        if callback.data == "admin:clear:yes":
            await storage.clear_basket()
            await callback.message.edit_text("Корзина очищена. Можно начинать новый сбор.")
        else:
            await callback.message.edit_text("Отменено, корзина не тронута.")
        await callback.answer()

    return router
