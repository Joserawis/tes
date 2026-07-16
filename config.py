import os
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
COMMAND_PREFIX = os.getenv("COMMAND_PREFIX", ".")

# Admin: Discord user ID dipisah koma di .env
# Contoh: ADMIN_IDS=123456789,987654321
_admin_raw = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = [int(x.strip()) for x in _admin_raw.split(",") if x.strip().isdigit()]

STARTING_BALANCE = 500
DAILY_REWARD = 1000
WEEKLY_REWARD = 5000
WORK_COOLDOWN = 30  # 30 detik
DAILY_COOLDOWN = 86400  # 24 jam
WEEKLY_COOLDOWN = 604800  # 7 hari

ROB_COOLDOWN = 300  # 5 menit
ROB_SUCCESS_RATE = 0.40
ROB_MIN_STEAL_PCT = 0.10
ROB_MAX_STEAL_PCT = 0.30
ROB_FAIL_FINE_PCT = 0.05
ROB_MIN_VICTIM_BALANCE = 500

# Promosi berdasarkan total kerja (bukan EXP)
JOBS = [
    {"id": 0, "name": "Pengangguran", "emoji": "😴", "min_pay": 50, "max_pay": 100, "works_needed": 0},
    {"id": 1, "name": "Mulung", "emoji": "🗑️", "min_pay": 120, "max_pay": 250, "works_needed": 100},
    {"id": 2, "name": "Nambang", "emoji": "⛏️", "min_pay": 250, "max_pay": 500, "works_needed": 500},
    {"id": 3, "name": "Mining", "emoji": "💎", "min_pay": 500, "max_pay": 1000, "works_needed": 1000},
    {"id": 4, "name": "Supervisor", "emoji": "👷", "min_pay": 1000, "max_pay": 2000, "works_needed": 2500},
    {"id": 5, "name": "Manager", "emoji": "📋", "min_pay": 2000, "max_pay": 4000, "works_needed": 5000},
    {"id": 6, "name": "CEO", "emoji": "👔", "min_pay": 4000, "max_pay": 8000, "works_needed": 10000},
]

SHOP_ITEMS = {
    "boost_kerja": {
        "name": "Boost Kerja",
        "emoji": "⚡",
        "price": 5000,
        "description": "Pendapatan kerja +25% selama 10x kerja",
        "type": "work_boost",
        "value": 0.25,
        "uses": 10,
    },
    "jam_kerja": {
        "name": "Jam Kerja Ekstra",
        "emoji": "⏰",
        "price": 3000,
        "description": "Cooldown kerja berkurang 50% selama 5x kerja",
        "type": "cooldown_reduce",
        "value": 0.5,
        "uses": 5,
    },
    "lucky_charm": {
        "name": "Lucky Charm",
        "emoji": "🍀",
        "price": 8000,
        "description": "Peluang menang casino +10% selama 5 game",
        "type": "lucky",
        "value": 0.10,
        "uses": 5,
    },
    "tiket_kerja": {
        "name": "Tiket Kerja",
        "emoji": "🎫",
        "price": 10000,
        "description": "Langsung +100 hitungan kerja untuk promosi",
        "type": "work_boost_count",
        "value": 100,
        "uses": 1,
    },
}

SLOT_SYMBOLS = ["🍒", "🍋", "🍊", "🍇", "💎", "7️⃣"]
SLOT_PAYOUTS = {
    "7️⃣7️⃣7️⃣": 10,
    "💎💎💎": 5,
    "🍇🍇🍇": 3,
    "🍊🍊🍊": 2,
    "🍋🍋🍋": 1.5,
    "🍒🍒🍒": 1.2,
}

ROULETTE_RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
ROULETTE_BLACK = {2, 4, 6, 8, 10, 11, 13, 15, 17, 20, 22, 24, 26, 28, 29, 31, 33, 35}
