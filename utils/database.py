import aiosqlite
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
DB_PATH = os.getenv("DB_PATH", "delato5.db")


async def init_db():
    """Initialize database with all required tables."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                full_name TEXT,
                phone TEXT,
                registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_blocked INTEGER DEFAULT 0
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                telegram_id INTEGER NOT NULL,
                qr_data TEXT,
                receipt_number TEXT,
                store_name TEXT,
                product_count INTEGER DEFAULT 1,
                purchase_amount REAL DEFAULT 0,
                purchase_date TEXT,
                chances_awarded INTEGER DEFAULT 1,
                verified INTEGER DEFAULT 0,
                verification_method TEXT DEFAULT 'manual',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS chances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                purchase_id INTEGER NOT NULL,
                chance_number INTEGER NOT NULL,
                is_winner INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (purchase_id) REFERENCES purchases(id)
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS giveaways (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                prize TEXT,
                winner_telegram_id INTEGER,
                winner_chance_id INTEGER,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ended_at TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS qr_codes_used (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                qr_hash TEXT UNIQUE NOT NULL,
                telegram_id INTEGER NOT NULL,
                used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.commit()
    print("✅ База данных инициализирована успешно")


async def register_user(telegram_id: int, username: str, full_name: str) -> dict:
    """Register or update user in database."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("""
            INSERT INTO users (telegram_id, username, full_name)
            VALUES (?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name
        """, (telegram_id, username, full_name))
        await db.commit()

        async with db.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ) as cursor:
            return dict(await cursor.fetchone())


async def get_user(telegram_id: int) -> dict | None:
    """Get user by telegram_id."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def update_user_phone(telegram_id: int, phone: str):
    """Update user phone number."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET phone = ? WHERE telegram_id = ?",
            (phone, telegram_id)
        )
        await db.commit()


async def is_qr_used(qr_hash: str) -> bool:
    """Check if QR code has been used before."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id FROM qr_codes_used WHERE qr_hash = ?", (qr_hash,)
        ) as cursor:
            return await cursor.fetchone() is not None


async def mark_qr_used(qr_hash: str, telegram_id: int):
    """Mark QR code as used."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO qr_codes_used (qr_hash, telegram_id) VALUES (?, ?)",
            (qr_hash, telegram_id)
        )
        await db.commit()


async def add_purchase(
    telegram_id: int,
    qr_data: str = None,
    receipt_number: str = None,
    store_name: str = None,
    product_count: int = 1,
    purchase_amount: float = 0,
    purchase_date: str = None,
    verified: bool = False,
    verification_method: str = "manual"
) -> int:
    """Add purchase record and return purchase ID."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT id FROM users WHERE telegram_id = ?", (telegram_id,)
        ) as cursor:
            user = await cursor.fetchone()

        if not user:
            return None

        user_id = user["id"]
        chances = product_count

        async with db.execute("""
            INSERT INTO purchases 
            (user_id, telegram_id, qr_data, receipt_number, store_name, 
             product_count, purchase_amount, purchase_date, chances_awarded,
             verified, verification_method)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, telegram_id, qr_data, receipt_number, store_name,
              product_count, purchase_amount, purchase_date, chances,
              1 if verified else 0, verification_method)) as cursor:
            purchase_id = cursor.lastrowid

        # Award chances
        async with db.execute(
            "SELECT COUNT(*) as cnt FROM chances WHERE telegram_id = ?",
            (telegram_id,)
        ) as cursor:
            row = await cursor.fetchone()
            current_count = row["cnt"]

        for i in range(chances):
            await db.execute("""
                INSERT INTO chances (telegram_id, purchase_id, chance_number)
                VALUES (?, ?, ?)
            """, (telegram_id, purchase_id, current_count + i + 1))

        await db.commit()
        return purchase_id


async def get_user_chances(telegram_id: int) -> int:
    """Get total number of chances for a user."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*) as cnt FROM chances WHERE telegram_id = ?",
            (telegram_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0


async def get_user_purchases(telegram_id: int) -> list:
    """Get all purchases for a user."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT * FROM purchases WHERE telegram_id = ?
            ORDER BY created_at DESC
        """, (telegram_id,)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def get_all_users(limit: int = 50, offset: int = 0) -> list:
    """Get all users with their stats."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT u.*, 
                   COUNT(DISTINCT p.id) as purchase_count,
                   COALESCE(SUM(p.chances_awarded), 0) as total_chances
            FROM users u
            LEFT JOIN purchases p ON u.telegram_id = p.telegram_id
            GROUP BY u.telegram_id
            ORDER BY total_chances DESC
            LIMIT ? OFFSET ?
        """, (limit, offset)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def get_stats() -> dict:
    """Get overall statistics."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as c:
            total_users = (await c.fetchone())[0]

        async with db.execute("SELECT COUNT(*) FROM purchases WHERE verified = 1") as c:
            total_purchases = (await c.fetchone())[0]

        async with db.execute("SELECT COUNT(*) FROM chances") as c:
            total_chances = (await c.fetchone())[0]

        async with db.execute("SELECT COUNT(*) FROM purchases WHERE verified = 0") as c:
            pending_purchases = (await c.fetchone())[0]

        return {
            "total_users": total_users,
            "total_purchases": total_purchases,
            "total_chances": total_chances,
            "pending_purchases": pending_purchases,
        }


async def conduct_draw(prize: str, description: str = "") -> dict | None:
    """Conduct a random draw and return winner info."""
    import random
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM chances") as cursor:
            all_chances = await cursor.fetchall()

        if not all_chances:
            return None

        winner_chance = random.choice(all_chances)
        winner_chance = dict(winner_chance)

        async with db.execute(
            "SELECT * FROM users WHERE telegram_id = ?",
            (winner_chance["telegram_id"],)
        ) as cursor:
            winner_user = dict(await cursor.fetchone())

        # Record giveaway
        await db.execute("""
            INSERT INTO giveaways 
            (name, description, prize, winner_telegram_id, winner_chance_id, status, ended_at)
            VALUES (?, ?, ?, ?, ?, 'completed', CURRENT_TIMESTAMP)
        """, ("Delato5 Розыгрыш", description, prize,
              winner_chance["telegram_id"], winner_chance["id"]))

        await db.execute(
            "UPDATE chances SET is_winner = 1 WHERE id = ?",
            (winner_chance["id"],)
        )
        await db.commit()

        return {
            "winner": winner_user,
            "chance": winner_chance,
            "total_chances": len(all_chances)
        }


async def get_pending_purchases() -> list:
    """Get unverified purchases for admin review."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT p.*, u.username, u.full_name, u.phone
            FROM purchases p
            JOIN users u ON p.telegram_id = u.telegram_id
            WHERE p.verified = 0
            ORDER BY p.created_at DESC
        """) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def verify_purchase(purchase_id: int, approved: bool):
    """Approve or reject a purchase."""
    async with aiosqlite.connect(DB_PATH) as db:
        if approved:
            await db.execute(
                "UPDATE purchases SET verified = 1 WHERE id = ?",
                (purchase_id,)
            )
        else:
            # Get purchase data first
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM purchases WHERE id = ?", (purchase_id,)
            ) as cursor:
                purchase = dict(await cursor.fetchone())

            # Remove associated chances
            await db.execute(
                "DELETE FROM chances WHERE purchase_id = ?", (purchase_id,)
            )
            await db.execute(
                "DELETE FROM purchases WHERE id = ?", (purchase_id,)
            )

        await db.commit()
