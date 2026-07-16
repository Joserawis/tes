import random
import time

import discord
from discord.ext import commands

import config
import database as db
from utils import calc_job_level, format_time, get_job, get_next_job


def apply_work_boosts(user: dict, base_pay: int) -> int:
    boosts = user.get("active_boosts", {})
    multiplier = 1.0
    if boosts.get("work_boost", 0) > 0:
        multiplier += boosts.get("work_boost_value", 0.25)
    return int(base_pay * multiplier)


def consume_boost(boosts: dict, boost_type: str) -> dict:
    if boost_type in boosts and boosts[boost_type] > 0:
        boosts[boost_type] -= 1
        if boosts[boost_type] <= 0:
            boosts.pop(boost_type, None)
            boosts.pop(f"{boost_type}_value", None)
    return boosts


def get_cooldown(user: dict) -> int:
    cooldown = config.WORK_COOLDOWN
    boosts = user.get("active_boosts", {})
    if boosts.get("cooldown_reduce", 0) > 0:
        cooldown = int(cooldown * (1 - boosts.get("cooldown_reduce_value", 0.5)))
    return max(1, cooldown)


class Economy(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="saldo", aliases=["balance", "bal", "uang"])
    async def saldo(self, ctx: commands.Context, member: discord.Member = None):
        """Lihat saldo kamu atau orang lain."""
        target = member or ctx.author
        user = db.get_user(target.id)
        job = get_job(user["job_level"])

        embed = discord.Embed(
            title=f"💰 Dompet {target.display_name}",
            color=discord.Color.gold(),
        )
        embed.add_field(name="Saldo", value=f"**{user['balance']:,}** 🪙", inline=True)
        embed.add_field(name="Jabatan", value=f"{job['emoji']} {job['name']}", inline=True)
        embed.add_field(name="Total Kerja", value=f"{user['work_count']:,}x", inline=True)
        embed.set_thumbnail(url=target.display_avatar.url)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="profile", aliases=["profil", "me"])
    async def profile(self, ctx: commands.Context, member: discord.Member = None):
        """Lihat profil lengkap player."""
        target = member or ctx.author
        user = db.get_user(target.id)
        job = get_job(user["job_level"])
        next_job = get_next_job(user["job_level"])

        embed = discord.Embed(
            title=f"📋 Profil {target.display_name}",
            color=discord.Color.blurple(),
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="💰 Saldo", value=f"{user['balance']:,} 🪙", inline=True)
        embed.add_field(name="💼 Jabatan", value=f"{job['emoji']} {job['name']}", inline=True)
        embed.add_field(name="🔨 Total Kerja", value=f"**{user['work_count']:,}** kali", inline=True)
        embed.add_field(name="💵 Gaji", value=f"{job['min_pay']:,} - {job['max_pay']:,} 🪙", inline=True)
        embed.add_field(name="🏴‍☠️ Rob Berhasil", value=f"{user['rob_success']:,}x", inline=True)
        embed.add_field(name="🚔 Rob Gagal", value=f"{user['rob_fail']:,}x", inline=True)
        embed.add_field(name="😭 Kena Rampok", value=f"{user['robbed_count']:,}x", inline=False)

        if next_job:
            sisa = next_job["works_needed"] - user["work_count"]
            embed.add_field(
                name="📈 Promosi Berikutnya",
                value=(
                    f"**{next_job['emoji']} {next_job['name']}**\n"
                    f"Butuh **{max(0, sisa):,}** kerja lagi "
                    f"({user['work_count']:,}/{next_job['works_needed']:,})"
                ),
                inline=False,
            )
        else:
            embed.add_field(name="🏆 Status", value="Jabatan tertinggi!", inline=False)

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="kerja", aliases=["work", "bekerja"])
    async def kerja(self, ctx: commands.Context):
        """Kerja untuk mendapatkan uang (cooldown 30 detik)."""
        user = db.get_user(ctx.author.id)
        cooldown = get_cooldown(user)
        elapsed = time.time() - user["last_work"]

        if elapsed < cooldown:
            remaining = cooldown - elapsed
            await ctx.send(
                f"⏳ Kamu capek! Istirahat dulu **{format_time(remaining)}** sebelum kerja lagi."
            )
            return

        job = get_job(user["job_level"])
        base_pay = random.randint(job["min_pay"], job["max_pay"])
        pay = apply_work_boosts(user, base_pay)

        boosts = user["active_boosts"].copy()
        if boosts.get("work_boost", 0) > 0:
            boosts = consume_boost(boosts, "work_boost")
        if boosts.get("cooldown_reduce", 0) > 0:
            boosts = consume_boost(boosts, "cooldown_reduce")

        new_work_count = user["work_count"] + 1
        old_level = user["job_level"]
        new_level = calc_job_level(new_work_count)
        promoted = new_level > old_level

        db.update_user(
            ctx.author.id,
            last_work=time.time(),
            work_count=new_work_count,
            job_level=new_level,
            active_boosts=boosts,
        )
        new_balance = db.add_balance(ctx.author.id, pay, "work", f"Kerja sebagai {job['name']}")

        messages = [
            f"Kamu bekerja sebagai **{job['emoji']} {job['name']}**",
            f"💵 Gaji: **+{pay:,}** 🪙",
            f"🔨 Kerja: **{new_work_count:,}** kali",
            f"💰 Saldo: **{new_balance:,}** 🪙",
        ]

        if promoted:
            new_job = get_job(new_level)
            messages.append(f"🎉 **PROMOSI!** Naik jadi **{new_job['emoji']} {new_job['name']}**!")

        await ctx.send("\n".join(messages))

    @commands.hybrid_command(name="jabatan", aliases=["job", "pekerjaan"])
    async def jabatan(self, ctx: commands.Context):
        """Lihat info jabatan dan daftar pekerjaan."""
        user = db.get_user(ctx.author.id)
        current = get_job(user["job_level"])
        next_job = get_next_job(user["job_level"])

        embed = discord.Embed(
            title="💼 Sistem Jabatan",
            description=f"Jabatanmu: **{current['emoji']} {current['name']}** ({user['work_count']:,} kerja)",
            color=discord.Color.blue(),
        )
        embed.add_field(
            name="Gaji Saat Ini",
            value=f"{current['min_pay']:,} - {current['max_pay']:,} 🪙",
            inline=False,
        )

        if next_job:
            sisa = next_job["works_needed"] - user["work_count"]
            embed.add_field(
                name="Promosi Berikutnya",
                value=(
                    f"**{next_job['emoji']} {next_job['name']}**\n"
                    f"Butuh **{max(0, sisa):,}** kerja lagi\n"
                    f"Gaji: {next_job['min_pay']:,} - {next_job['max_pay']:,} 🪙"
                ),
                inline=False,
            )
        else:
            embed.add_field(name="Status", value="🏆 Kamu sudah di jabatan tertinggi!", inline=False)

        job_list = []
        for job in config.JOBS:
            marker = "▶️" if job["id"] == user["job_level"] else "▫️"
            job_list.append(
                f"{marker} {job['emoji']} **{job['name']}** — "
                f"{job['min_pay']:,}-{job['max_pay']:,}🪙 "
                f"({job['works_needed']:,} kerja)"
            )

        embed.add_field(name="Daftar Jabatan", value="\n".join(job_list), inline=False)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="rob", aliases=["rampok", "maling"])
    async def rob(self, ctx: commands.Context, target: discord.Member):
        """Coba rampok uang player lain."""
        if target.bot:
            await ctx.send("❌ Tidak bisa rampok bot.")
            return
        if target.id == ctx.author.id:
            await ctx.send("❌ Tidak bisa rampok diri sendiri.")
            return

        user = db.get_user(ctx.author.id)
        victim = db.get_user(target.id)
        elapsed = time.time() - user["last_rob"]

        if elapsed < config.ROB_COOLDOWN:
            remaining = config.ROB_COOLDOWN - elapsed
            await ctx.send(f"⏳ Tunggu **{format_time(remaining)}** sebelum rampok lagi.")
            return

        if victim["balance"] < config.ROB_MIN_VICTIM_BALANCE:
            await ctx.send(
                f"❌ **{target.display_name}** terlalu miskin "
                f"(min {config.ROB_MIN_VICTIM_BALANCE:,} 🪙)."
            )
            return

        success = random.random() < config.ROB_SUCCESS_RATE

        if success:
            pct = random.uniform(config.ROB_MIN_STEAL_PCT, config.ROB_MAX_STEAL_PCT)
            stolen = max(1, int(victim["balance"] * pct))

            db.add_balance(target.id, -stolen, "robbed", f"Dirampok {ctx.author}")
            robber_balance = db.add_balance(ctx.author.id, stolen, "rob", f"Rampok {target}")

            db.update_user(
                ctx.author.id,
                last_rob=time.time(),
                rob_success=user["rob_success"] + 1,
            )
            db.update_user(target.id, robbed_count=victim["robbed_count"] + 1)

            await ctx.send(
                f"🏴‍☠️ **BERHASIL!** Kamu rampok **{target.display_name}** dan dapat **{stolen:,}** 🪙!\n"
                f"💰 Saldo kamu: **{robber_balance:,}** 🪙"
            )
        else:
            fine = max(1, int(user["balance"] * config.ROB_FAIL_FINE_PCT))
            fine = min(fine, user["balance"])
            new_balance = db.add_balance(ctx.author.id, -fine, "rob_fail", "Gagal rampok")

            db.update_user(
                ctx.author.id,
                last_rob=time.time(),
                rob_fail=user["rob_fail"] + 1,
            )

            await ctx.send(
                f"🚔 **KETANGKAP!** Rampok **{target.display_name}** gagal!\n"
                f"Denda: **-{fine:,}** 🪙\n"
                f"💰 Saldo: **{new_balance:,}** 🪙"
            )

    @commands.hybrid_command(name="daily", aliases=["harian", "d"])
    async def daily(self, ctx: commands.Context):
        """Klaim bonus harian."""
        user = db.get_user(ctx.author.id)
        elapsed = time.time() - user["last_daily"]

        if elapsed < config.DAILY_COOLDOWN:
            remaining = config.DAILY_COOLDOWN - elapsed
            await ctx.send(f"⏳ Daily sudah diklaim. Coba lagi dalam **{format_time(remaining)}**.")
            return

        db.update_user(ctx.author.id, last_daily=time.time())
        new_balance = db.add_balance(
            ctx.author.id, config.DAILY_REWARD, "daily", "Bonus harian"
        )

        await ctx.send(
            f"🎁 **Daily Reward!**\n"
            f"Kamu dapat **{config.DAILY_REWARD:,}** 🪙\n"
            f"💰 Saldo: **{new_balance:,}** 🪙"
        )

    @commands.hybrid_command(name="weekly", aliases=["mingguan", "w"])
    async def weekly(self, ctx: commands.Context):
        """Klaim bonus mingguan."""
        user = db.get_user(ctx.author.id)
        elapsed = time.time() - user.get("last_weekly", 0)

        if elapsed < config.WEEKLY_COOLDOWN:
            remaining = config.WEEKLY_COOLDOWN - elapsed
            await ctx.send(f"⏳ Weekly sudah diklaim. Coba lagi dalam **{format_time(remaining)}**.")
            return

        db.update_user(ctx.author.id, last_weekly=time.time())
        new_balance = db.add_balance(
            ctx.author.id, config.WEEKLY_REWARD, "weekly", "Bonus mingguan"
        )

        await ctx.send(
            f"🎁 **Weekly Reward!**\n"
            f"Kamu dapat **{config.WEEKLY_REWARD:,}** 🪙\n"
            f"💰 Saldo: **{new_balance:,}** 🪙"
        )

    @commands.hybrid_command(name="transfer", aliases=["kirim", "pay"])
    async def transfer(self, ctx: commands.Context, member: discord.Member, amount: int):
        """Transfer uang ke user lain."""
        if member.bot:
            await ctx.send("❌ Tidak bisa transfer ke bot.")
            return
        if member.id == ctx.author.id:
            await ctx.send("❌ Tidak bisa transfer ke diri sendiri.")
            return
        if amount <= 0:
            await ctx.send("❌ Jumlah harus lebih dari 0.")
            return

        user = db.get_user(ctx.author.id)
        if user["balance"] < amount:
            await ctx.send(f"❌ Saldo tidak cukup. Kamu punya **{user['balance']:,}** 🪙")
            return

        db.add_balance(ctx.author.id, -amount, "transfer_out", f"Transfer ke {member}")
        new_balance = db.add_balance(member.id, amount, "transfer_in", f"Transfer dari {ctx.author}")

        await ctx.send(
            f"✅ **{ctx.author.display_name}** transfer **{amount:,}** 🪙 ke **{member.display_name}**\n"
            f"💰 Saldo kamu: **{new_balance:,}** 🪙"
        )

    @commands.hybrid_command(name="leaderboard", aliases=["lb", "top", "ranking"])
    async def leaderboard(self, ctx: commands.Context, tipe: str = "uang"):
        """Ranking terkaya atau paling rajin kerja."""
        tipe = tipe.lower()

        if tipe in ("kerja", "work", "rajin"):
            rows = db.get_work_leaderboard(10)
            title = "🔨 Leaderboard Paling Rajin Kerja"
            fmt = lambda r: f"<@{r['user_id']}> — **{r['work_count']:,}** kerja"
        else:
            rows = db.get_leaderboard(10)
            title = "🏆 Leaderboard Terkaya"
            fmt = lambda r: (
                f"<@{r['user_id']}> — **{r['balance']:,}** 🪙 "
                f"({get_job(r['job_level'])['emoji']} {get_job(r['job_level'])['name']})"
            )

        if not rows:
            await ctx.send("Belum ada data.")
            return

        embed = discord.Embed(title=title, color=discord.Color.gold())
        medals = ["🥇", "🥈", "🥉"]
        lines = []
        for i, row in enumerate(rows):
            medal = medals[i] if i < 3 else f"**{i+1}.**"
            lines.append(f"{medal} {fmt(row)}")

        embed.description = "\n".join(lines)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="kira", aliases=["bot", "about"])
    async def kira(self, ctx: commands.Context, *args):
        """Info bot Kira atau jalankan subcommand seperti `kira bj 100`."""
        if not args:
            prefix = db.get_guild_prefix(ctx.guild.id, config.COMMAND_PREFIX) if ctx.guild else config.COMMAND_PREFIX
            await ctx.send(
                f"🤖 Nama bot: **Kira**\n"
                f"Prefix aktif: `{prefix}` atau `.`\n"
                f"Contoh: `kira bj 100`, `kira bj all`, `kira slot 100`"
            )
            return

        subcommand = args[0].lower()
        casino = self.bot.get_cog("Casino")
        if casino is None:
            await ctx.send("❌ Modul casino belum siap.")
            return

        if subcommand in {"bj", "blackjack", "21"}:
            if len(args) < 2:
                await ctx.send("❌ Format: `kira bj 100` atau `kira bj all`")
                return
            bet = args[1]
            await ctx.invoke(casino.blackjack, bet=bet)
            return

        if subcommand in {"slot", "slots"}:
            if len(args) < 2:
                await ctx.send("❌ Format: `kira slot 100`")
                return
            try:
                bet = int(args[1])
            except ValueError:
                await ctx.send("❌ Taruhan slot harus angka.")
                return
            await ctx.invoke(casino.slot, bet=bet)
            return

        if subcommand in {"cf", "coinflip", "koin"}:
            if len(args) < 3:
                await ctx.send("❌ Format: `kira cf 100 kepala`")
                return
            try:
                bet = int(args[1])
            except ValueError:
                await ctx.send("❌ Taruhan coinflip harus angka.")
                return
            choice = " ".join(args[2:])
            await ctx.invoke(casino.coinflip, bet=bet, choice=choice)
            return

        await ctx.send("❌ Subcommand yang tersedia: `bj`, `slot`, `cf`")

    @commands.hybrid_command(name="bantuan", aliases=["help", "commands", "cmd", "menu"])
    async def bantuan(self, ctx: commands.Context):
        """Tampilkan semua perintah bot."""
        prefix = db.get_guild_prefix(ctx.guild.id, config.COMMAND_PREFIX) if ctx.guild else config.COMMAND_PREFIX
        embed = discord.Embed(
            title="🤖 DCBot — Daftar Perintah",
            description="Bisa pakai **slash command** `/` atau **prefix** `" + prefix + "`",
            color=discord.Color.purple(),
        )
        embed.add_field(
            name="💰 Ekonomi",
            value=(
                "`/saldo` `/profile` `/kerja` `/jabatan`\n"
                "`/rob` `/daily` `/transfer` `/leaderboard`"
            ),
            inline=False,
        )
        embed.add_field(
            name="🛒 Toko",
            value="`/toko` `/beli` `/inventori` `/pakai`",
            inline=False,
        )
        embed.add_field(
            name="🎰 Casino",
            value="`/slot` `/coinflip` `/roulette` `/blackjack` `/hit` `/stand`",
            inline=False,
        )
        embed.add_field(
            name="🎁 Bonus",
            value="`/daily` `/weekly` `/kira`",
            inline=False,
        )
        embed.add_field(
            name="🔧 Admin",
            value=(
                "`/addduit` `/removeduit` `/setduit`\n"
                "`/setjabatan` `/addkerja` `/resetcooldown`\n"
                "`/giveitem` `/resetuser` `/setprefix`"
            ),
            inline=False,
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Economy(bot))
