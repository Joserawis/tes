import json
import os
import sqlite3
import time
from pathlib import Path

# DB_PATH bisa dioverride lewat env var DB_PATH (penting buat Railway Volume,
# karena filesystem default Railway itu ephemeral / ke-reset tiap deploy).
DB_PATH = Path(os.getenv("DB_PATH", str(Path(__file__).parent / "data" / "economy.db")))


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _migrate(conn: sqlite3.Connection):
    columns = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    migrations = {
        "work_count": "INTEGER NOT NULL DEFAULT 0",
        "last_rob": "REAL DEFAULT 0",
        "rob_success": "INTEGER NOT NULL DEFAULT 0",
        "rob_fail": "INTEGER NOT NULL DEFAULT 0",
        "robbed_count": "INTEGER NOT NULL DEFAULT 0",
        "last_weekly": "REAL DEFAULT 0",
    }
    for col, typedef in migrations.items():
        if col not in columns:
            conn.execute(f"ALTER TABLE users ADD COLUMN {col} {typedef}")


def init_db():
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                balance INTEGER NOT NULL DEFAULT 500,
                job_level INTEGER NOT NULL DEFAULT 0,
                job_exp INTEGER NOT NULL DEFAULT 0,
                work_count INTEGER NOT NULL DEFAULT 0,
                last_work REAL DEFAULT 0,
                last_daily REAL DEFAULT 0,
                last_weekly REAL DEFAULT 0,
                last_rob REAL DEFAULT 0,
                rob_success INTEGER NOT NULL DEFAULT 0,
                rob_fail INTEGER NOT NULL DEFAULT 0,
                robbed_count INTEGER NOT NULL DEFAULT 0,
                inventory TEXT NOT NULL DEFAULT '{}',
                active_boosts TEXT NOT NULL DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                type TEXT NOT NULL,
                amount INTEGER NOT NULL,
                description TEXT,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS guild_prefixes (
                guild_id INTEGER PRIMARY KEY,
                prefix TEXT NOT NULL
            );
        """)
        _migrate(conn)
        conn.commit()


def get_user(user_id: int) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()

        if row is None:
            from config import STARTING_BALANCE
            conn.execute(
                "INSERT INTO users (user_id, balance) VALUES (?, ?)",
                (user_id, STARTING_BALANCE),
            )
            conn.commit()
            return get_user(user_id)

        return {
            "user_id": row["user_id"],
            "balance": row["balance"],
            "job_level": row["job_level"],
            "job_exp": row["job_exp"],
            "work_count": row["work_count"] if "work_count" in row.keys() else 0,
            "last_work": row["last_work"],
            "last_daily": row["last_daily"],
            "last_weekly": row["last_weekly"] if "last_weekly" in row.keys() else 0,
            "last_rob": row["last_rob"] if "last_rob" in row.keys() else 0,
            "rob_success": row["rob_success"] if "rob_success" in row.keys() else 0,
            "rob_fail": row["rob_fail"] if "rob_fail" in row.keys() else 0,
            "robbed_count": row["robbed_count"] if "robbed_count" in row.keys() else 0,
            "inventory": json.loads(row["inventory"]),
            "active_boosts": json.loads(row["active_boosts"]),
        }


def update_user(user_id: int, **kwargs):
    if not kwargs:
        return

    fields = []
    values = []
    for key, value in kwargs.items():
        if key in ("inventory", "active_boosts") and isinstance(value, dict):
            value = json.dumps(value)
        fields.append(f"{key} = ?")
        values.append(value)

    values.append(user_id)
    with get_connection() as conn:
        conn.execute(
            f"UPDATE users SET {', '.join(fields)} WHERE user_id = ?",
            values,
        )
        conn.commit()


def add_balance(user_id: int, amount: int, tx_type: str, description: str = ""):
    user = get_user(user_id)
    new_balance = user["balance"] + amount
    update_user(user_id, balance=new_balance)

    with get_connection() as conn:
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, description, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, tx_type, amount, description, time.time()),
        )
        conn.commit()

    return new_balance


def get_guild_prefix(guild_id: int, default: str) -> str:
    """Ambil custom prefix punya server. Kalau belum diset, pakai default dari .env."""
    if guild_id is None:
        return default
    with get_connection() as conn:
        row = conn.execute(
            "SELECT prefix FROM guild_prefixes WHERE guild_id = ?", (guild_id,)
        ).fetchone()
        return row["prefix"] if row else default


def set_guild_prefix(guild_id: int, prefix: str):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO guild_prefixes (guild_id, prefix) VALUES (?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET prefix = excluded.prefix
            """,
            (guild_id, prefix),
        )
        conn.commit()


def get_leaderboard(limit: int = 10) -> list:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT user_id, balance, job_level, work_count FROM users ORDER BY balance DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_work_leaderboard(limit: int = 10) -> list:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT user_id, balance, job_level, work_count FROM users ORDER BY work_count DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
