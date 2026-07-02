"""Слой доступа к SQLite: пользователи, общая корзина и отметки «готово»."""

from __future__ import annotations

from dataclasses import dataclass

import aiosqlite

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    tg_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    first_seen TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS basket_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,
    xml_id TEXT NOT NULL,
    name TEXT NOT NULL,
    price REAL NOT NULL DEFAULT 0,
    quantity REAL NOT NULL DEFAULT 1,
    url TEXT,
    added_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS ready_users (
    tg_id INTEGER PRIMARY KEY,
    marked_at TEXT DEFAULT (datetime('now'))
);
"""


@dataclass
class BasketItem:
    id: int
    tg_id: int
    product_id: str
    xml_id: str
    name: str
    price: float
    quantity: float
    url: str | None
    username: str | None = None
    full_name: str | None = None

    @property
    def line_total(self) -> float:
        return round(self.price * self.quantity, 2)


class Storage:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path

    async def init(self) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.executescript(_SCHEMA)
            await db.commit()

    async def ensure_user(self, tg_id: int, username: str | None, full_name: str | None) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(
                """
                INSERT INTO users (tg_id, username, full_name)
                VALUES (?, ?, ?)
                ON CONFLICT(tg_id) DO UPDATE SET username = excluded.username,
                                                  full_name = excluded.full_name
                """,
                (tg_id, username, full_name),
            )
            await db.commit()

    async def get_all_user_ids(self) -> list[int]:
        async with aiosqlite.connect(self._db_path) as db:
            cursor = await db.execute("SELECT tg_id FROM users")
            rows = await cursor.fetchall()
            return [row[0] for row in rows]

    async def add_item(
        self,
        tg_id: int,
        product_id: str,
        xml_id: str,
        name: str,
        price: float,
        url: str | None,
        quantity: float = 1.0,
    ) -> BasketItem:
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM basket_items WHERE tg_id = ? AND xml_id = ?",
                (tg_id, xml_id),
            )
            existing = await cursor.fetchone()

            if existing is not None:
                new_qty = existing["quantity"] + quantity
                await db.execute(
                    "UPDATE basket_items SET quantity = ?, name = ?, price = ?, url = ? WHERE id = ?",
                    (new_qty, name, price, url, existing["id"]),
                )
                await db.commit()
                return BasketItem(
                    id=existing["id"],
                    tg_id=tg_id,
                    product_id=product_id,
                    xml_id=xml_id,
                    name=name,
                    price=price,
                    quantity=new_qty,
                    url=url,
                )

            cursor = await db.execute(
                """
                INSERT INTO basket_items (tg_id, product_id, xml_id, name, price, quantity, url)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (tg_id, product_id, xml_id, name, price, quantity, url),
            )
            await db.commit()
            return BasketItem(
                id=cursor.lastrowid,
                tg_id=tg_id,
                product_id=product_id,
                xml_id=xml_id,
                name=name,
                price=price,
                quantity=quantity,
                url=url,
            )

    async def get_item(self, item_id: int) -> BasketItem | None:
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM basket_items WHERE id = ?", (item_id,))
            row = await cursor.fetchone()
            return self._row_to_item(row) if row else None

    async def get_user_items(self, tg_id: int) -> list[BasketItem]:
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM basket_items WHERE tg_id = ? ORDER BY added_at", (tg_id,)
            )
            rows = await cursor.fetchall()
            return [self._row_to_item(row) for row in rows]

    async def get_all_items(self) -> list[BasketItem]:
        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT bi.*, u.username AS username, u.full_name AS full_name
                FROM basket_items bi
                LEFT JOIN users u ON u.tg_id = bi.tg_id
                ORDER BY bi.tg_id, bi.added_at
                """
            )
            rows = await cursor.fetchall()
            return [self._row_to_item(row) for row in rows]

    async def update_quantity(self, item_id: int, delta: float, min_qty: float = 1, max_qty: float = 20) -> BasketItem | None:
        item = await self.get_item(item_id)
        if item is None:
            return None
        new_qty = max(min_qty, min(max_qty, item.quantity + delta))
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("UPDATE basket_items SET quantity = ? WHERE id = ?", (new_qty, item_id))
            await db.commit()
        item.quantity = new_qty
        return item

    async def delete_item(self, item_id: int) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("DELETE FROM basket_items WHERE id = ?", (item_id,))
            await db.commit()

    async def clear_basket(self) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("DELETE FROM basket_items")
            await db.execute("DELETE FROM ready_users")
            await db.commit()

    async def set_ready(self, tg_id: int) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO ready_users (tg_id, marked_at) VALUES (?, datetime('now'))",
                (tg_id,),
            )
            await db.commit()

    async def unset_ready(self, tg_id: int) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("DELETE FROM ready_users WHERE tg_id = ?", (tg_id,))
            await db.commit()

    async def is_ready(self, tg_id: int) -> bool:
        async with aiosqlite.connect(self._db_path) as db:
            cursor = await db.execute("SELECT 1 FROM ready_users WHERE tg_id = ?", (tg_id,))
            return await cursor.fetchone() is not None

    async def get_ready_tg_ids(self) -> set[int]:
        async with aiosqlite.connect(self._db_path) as db:
            cursor = await db.execute("SELECT tg_id FROM ready_users")
            rows = await cursor.fetchall()
            return {row[0] for row in rows}

    @staticmethod
    def _row_to_item(row: aiosqlite.Row) -> BasketItem:
        keys = row.keys()
        return BasketItem(
            id=row["id"],
            tg_id=row["tg_id"],
            product_id=row["product_id"],
            xml_id=row["xml_id"],
            name=row["name"],
            price=row["price"],
            quantity=row["quantity"],
            url=row["url"],
            username=row["username"] if "username" in keys else None,
            full_name=row["full_name"] if "full_name" in keys else None,
        )
