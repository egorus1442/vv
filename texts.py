"""Тексты и форматирование сообщений."""

from __future__ import annotations

from collections import defaultdict

from db import BasketItem

WELCOME_USER = (
    "Привет! 👋\n\n"
    "Я помогу собрать общий заказ из ВкусВилла.\n\n"
    "1. Скидывай мне ссылки на товары с сайта vkusvill.ru (можно несколько за раз "
    "или по одной).\n"
    "2. Когда добавишь всё, что нужно — нажми «✅ Готово, всё скинул(а)».\n"
    "3. Дальше администратор соберёт общую корзину и оформит заказ.\n\n"
    "Посмотреть, что уже добавлено, можно кнопкой «🧺 Моя корзина»."
)

WELCOME_ADMIN = (
    "Привет, админ! 👋\n\n"
    "Пользователи будут присылать боту ссылки на товары ВкусВилла — они автоматически "
    "попадают в общую корзину.\n\n"
    "Когда все нужные участники нажмут «Готово», можно:\n"
    "• посмотреть общую корзину — «🧺 Вся корзина»;\n"
    "• проверить, кто уже готов — «👥 Кто готов»;\n"
    "• сформировать ссылку на корзину ВкусВилл — «✅ Сформировать ссылку».\n\n"
    "Ссылку нужно будет открыть на телефоне (там, где вы авторизованы в ВкусВилле) "
    "и оформить заказ вручную."
)

HELP_USER = (
    "Как пользоваться ботом:\n\n"
    "1️⃣ Открой карточку товара на vkusvill.ru и поделись ссылкой сюда, в чат с ботом "
    "(можно скопировать ссылку прямо из приложения ВкусВилл).\n"
    "2️⃣ Товар добавится в общую корзину с количеством 1 шт. Изменить количество или "
    "удалить товар можно в разделе «🧺 Моя корзина».\n"
    "3️⃣ Когда добавишь всё нужное — нажми «✅ Готово, всё скинул(а)», админ увидит, "
    "что ты закончил(а).\n"
    "4️⃣ Если нужно что-то ещё добавить — просто скинь ещё ссылку, можно повторно "
    "нажать «Готово»."
)

HELP_ADMIN = (
    "Как пользоваться ботом (админ):\n\n"
    "• Все ссылки от пользователей копятся в одной общей корзине.\n"
    "• «🧺 Вся корзина» — список всех товаров с разбивкой по участникам.\n"
    "• «👥 Кто готов» — кто уже нажал «Готово», а кто ещё добавляет товары.\n"
    "• «📢 Напомнить участникам» — разошлёт напоминание всем, кто писал боту.\n"
    "• «✅ Сформировать ссылку» — соберёт итоговую ссылку на корзину ВкусВилл "
    "(share_basket), которую нужно открыть на телефоне, авторизованном в ВкусВилле, "
    "и оформить заказ руками. После этого корзина в боте автоматически очищается "
    "и можно начинать новый сбор.\n"
    "• «🗑 Очистить корзину» — очистить всё вручную, не дожидаясь оформления."
)

NO_ADMIN_ACCESS = "Эта команда доступна только администратору бота."


def display_name(username: str | None, full_name: str | None, tg_id: int) -> str:
    if full_name:
        return full_name
    if username:
        return f"@{username}"
    return f"id{tg_id}"


def format_qty(quantity: float) -> str:
    if float(quantity).is_integer():
        return str(int(quantity))
    return f"{quantity:g}"


def format_user_basket(items: list[BasketItem]) -> str:
    if not items:
        return "Твоя корзина пока пуста. Скинь ссылку на товар с vkusvill.ru, чтобы добавить его."

    lines = ["🧺 Твоя корзина:\n"]
    total = 0.0
    for item in items:
        price_part = f" · {item.price:.0f}₽" if item.price else ""
        lines.append(f"• {item.name} — {format_qty(item.quantity)} шт{price_part}")
        total += item.line_total

    if total:
        lines.append(f"\nИтого: {total:.0f}₽")

    return "\n".join(lines)


def format_admin_full_basket(items: list[BasketItem], ready_ids: set[int]) -> str:
    if not items:
        return "Общая корзина пока пуста — никто ещё не добавил товары."

    by_user: dict[int, list[BasketItem]] = defaultdict(list)
    for item in items:
        by_user[item.tg_id].append(item)

    lines = ["🧺 Общая корзина:\n"]
    grand_total = 0.0

    for tg_id, user_items in by_user.items():
        name = display_name(user_items[0].username, user_items[0].full_name, tg_id)
        ready_mark = "✅" if tg_id in ready_ids else "⏳"
        lines.append(f"{ready_mark} {name}:")
        user_total = 0.0
        for item in user_items:
            price_part = f" · {item.price:.0f}₽" if item.price else ""
            lines.append(f"   • {item.name} — {format_qty(item.quantity)} шт{price_part}")
            user_total += item.line_total
        if user_total:
            lines.append(f"   Подытог: {user_total:.0f}₽")
        lines.append("")
        grand_total += user_total

    if grand_total:
        lines.append(f"Итого по всем: {grand_total:.0f}₽")

    return "\n".join(lines).strip()


def format_who_is_ready(items: list[BasketItem], ready_ids: set[int]) -> str:
    if not items:
        return "Пока никто не добавил товары в корзину."

    by_user: dict[int, BasketItem] = {}
    for item in items:
        by_user.setdefault(item.tg_id, item)

    ready_lines = []
    not_ready_lines = []
    for tg_id, item in by_user.items():
        name = display_name(item.username, item.full_name, tg_id)
        if tg_id in ready_ids:
            ready_lines.append(f"✅ {name}")
        else:
            not_ready_lines.append(f"⏳ {name}")

    parts = []
    if ready_lines:
        parts.append("Готовы:\n" + "\n".join(ready_lines))
    if not_ready_lines:
        parts.append("Ещё добавляют:\n" + "\n".join(not_ready_lines))
    return "\n\n".join(parts)
