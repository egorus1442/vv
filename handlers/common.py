"""Общие команды: /start, /help и кнопка помощи."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

import keyboards
import texts
from config import Config
from db import Storage

router = Router(name="common")


@router.message(CommandStart())
async def cmd_start(message: Message, config: Config, storage: Storage) -> None:
    await storage.ensure_user(
        message.from_user.id, message.from_user.username, message.from_user.full_name
    )

    if message.from_user.id == config.admin_id:
        await message.answer(texts.WELCOME_ADMIN, reply_markup=keyboards.admin_menu())
    else:
        await message.answer(texts.WELCOME_USER, reply_markup=keyboards.user_menu())


@router.message(Command("help"))
@router.message(F.text == keyboards.BTN_HELP)
async def cmd_help(message: Message, config: Config) -> None:
    if message.from_user.id == config.admin_id:
        await message.answer(texts.HELP_ADMIN)
    else:
        await message.answer(texts.HELP_USER)
