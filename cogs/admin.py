import discord
from discord.ext import commands

import config
import database as db
from utils import is_admin


def admin_only():
    async def predicate(ctx: commands.Context):
        if is_admin(ctx.author.id, ctx.author if isinstance(ctx.author, discord.Member) else None):
            return True
        raise commands.CheckFailure("❌ Kamu bukan admin bot.")

    return commands.check(predicate)


class Admin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="addduit", aliases=["addmoney", "addbal"])
    @admin_only()
    async def addduit(self, ctx: commands.Context, member: discord.Member, jumlah: int):
        """[Admin] Tambah uang ke user."""
        if jumlah <= 0:
            await ctx.send("❌ Jumlah harus lebih dari 0.")
            return

        new_balance = db.add_balance(member.id, jumlah, "admin_add", f"Admin add by {ctx.author}")
        await ctx.send(
            f"✅ **+{jumlah:,}** 🪙 ditambahkan ke **{member.display_name}**\n"
            f"💰 Saldo baru: **{new_balance:,}** 🪙"
        )

    @commands.hybrid_command(name="removeduit", aliases=["removemoney", "removebal"])
    @admin_only()
    async def removeduit(self, ctx: commands.Context, member: discord.Member, jumlah: int):
        """[Admin] Kurangi uang user."""
        if jumlah <= 0:
            await ctx.send("❌ Jumlah harus lebih dari 0.")
            return

        new_balance = db.add_balance(member.id, -jumlah, "admin_remove", f"Admin remove by {ctx.author}")
        await ctx.send(
            f"✅ **-{jumlah:,}** 🪙 dari **{member.display_name}**\n"
            f"💰 Saldo baru: **{new_balance:,}** 🪙"
        )

    @commands.hybrid_command(name="setduit", aliases=["setmoney", "setbal"])
    @admin_only()
    async def setduit(self, ctx: commands.Context, member: discord.Member, jumlah: int):
        """[Admin] Set saldo user."""
        if jumlah < 0:
            await ctx.send("❌ Saldo tidak boleh negatif.")
            return

        user = db.get_user(member.id)
        diff = jumlah - user["balance"]
        db.update_user(member.id, balance=jumlah)
        await ctx.send(
            f"✅ Saldo **{member.display_name}** diset ke **{jumlah:,}** 🪙 "
            f"({'+' if diff >= 0 else ''}{diff:,})"
        )

    @commands.hybrid_command(name="setjabatan", aliases=["setjob"])
    @admin_only()
    async def setjabatan(self, ctx: commands.Context, member: discord.Member, level: int):
        """[Admin] Set jabatan user (0-6)."""
        if level < 0 or level >= len(config.JOBS):
            await ctx.send(f"❌ Level jabatan harus 0-{len(config.JOBS) - 1}.")
            return

        job = config.JOBS[level]
        db.update_user(member.id, job_level=level, work_count=job["works_needed"])
        await ctx.send(
            f"✅ **{member.display_name}** sekarang **{job['emoji']} {job['name']}** "
            f"(kerja: {job['works_needed']:,})"
        )

    @commands.hybrid_command(name="addkerja", aliases=["addwork"])
    @admin_only()
    async def addkerja(self, ctx: commands.Context, member: discord.Member, jumlah: int):
        """[Admin] Tambah hitungan kerja user."""
        if jumlah <= 0:
            await ctx.send("❌ Jumlah harus lebih dari 0.")
            return

        from utils import calc_job_level, get_job

        user = db.get_user(member.id)
        new_count = user["work_count"] + jumlah
        new_level = calc_job_level(new_count)
        db.update_user(member.id, work_count=new_count, job_level=new_level)

        job = get_job(new_level)
        await ctx.send(
            f"✅ **{member.display_name}** +{jumlah:,} kerja → total **{new_count:,}**\n"
            f"Jabatan: **{job['emoji']} {job['name']}**"
        )

    @commands.hybrid_command(name="resetcooldown", aliases=["resetcd"])
    @admin_only()
    async def resetcooldown(
        self,
        ctx: commands.Context,
        member: discord.Member,
        tipe: str = "semua",
    ):
        """[Admin] Reset cooldown kerja/rob/daily user."""
        tipe = tipe.lower()
        updates = {}

        if tipe in ("semua", "all", "kerja", "work"):
            updates["last_work"] = 0
        if tipe in ("semua", "all", "rob"):
            updates["last_rob"] = 0
        if tipe in ("semua", "all", "daily"):
            updates["last_daily"] = 0

        if not updates:
            await ctx.send("❌ Tipe: `kerja`, `rob`, `daily`, atau `semua`.")
            return

        db.update_user(member.id, **updates)
        await ctx.send(f"✅ Cooldown **{tipe}** direset untuk **{member.display_name}**.")

    @commands.hybrid_command(name="giveitem", aliases=["give"])
    @admin_only()
    async def giveitem(self, ctx: commands.Context, member: discord.Member, item_id: str, jumlah: int = 1):
        """[Admin] Beri item ke user."""
        item_id = item_id.lower()
        if item_id not in config.SHOP_ITEMS:
            await ctx.send(f"❌ Item tidak valid. Tersedia: {', '.join(config.SHOP_ITEMS.keys())}")
            return
        if jumlah <= 0:
            await ctx.send("❌ Jumlah harus lebih dari 0.")
            return

        user = db.get_user(member.id)
        inventory = user["inventory"]
        inventory[item_id] = inventory.get(item_id, 0) + jumlah
        db.update_user(member.id, inventory=inventory)

        item = config.SHOP_ITEMS[item_id]
        await ctx.send(
            f"✅ **{item['emoji']} {item['name']}** x{jumlah} diberikan ke **{member.display_name}**"
        )

    @commands.hybrid_command(name="setprefix", aliases=["prefix"])
    @admin_only()
    async def setprefix(self, ctx: commands.Context, prefix: str):
        """[Admin] Ganti prefix bot khusus untuk server ini."""
        if not ctx.guild:
            await ctx.send("❌ Command ini cuma bisa dipakai di server.")
            return
        if len(prefix) > 5 or " " in prefix:
            await ctx.send("❌ Prefix maksimal 5 karakter, tanpa spasi.")
            return

        db.set_guild_prefix(ctx.guild.id, prefix)
        await ctx.send(
            f"✅ Prefix server ini sekarang: `{prefix}`\n"
            f"(slash command tetap pakai `/`, ini cuma buat prefix command kayak `{prefix}kerja`)"
        )

    @commands.hybrid_command(name="resetuser", aliases=["resetdata"])
    @admin_only()
    async def resetuser(self, ctx: commands.Context, member: discord.Member):
        """[Admin] Reset data ekonomi user."""
        db.update_user(
            member.id,
            balance=config.STARTING_BALANCE,
            job_level=0,
            work_count=0,
            job_exp=0,
            last_work=0,
            last_daily=0,
            last_rob=0,
            rob_success=0,
            rob_fail=0,
            robbed_count=0,
            inventory={},
            active_boosts={},
        )
        await ctx.send(f"✅ Data **{member.display_name}** direset ke default.")


async def setup(bot: commands.Bot):
    await bot.add_cog(Admin(bot))
