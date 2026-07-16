import os

import discord
from discord import app_commands
from discord.ext import commands

import config
import database as db


async def get_prefix(bot: commands.Bot, message: discord.Message):
    """Prefix dinamis: tiap server bisa punya prefix sendiri (lihat /setprefix)."""
    default = config.COMMAND_PREFIX
    if message.guild is None:
        return commands.when_mentioned_or(default, "kira")(bot, message)
    prefix = db.get_guild_prefix(message.guild.id, default)
    return commands.when_mentioned_or(prefix, ".", "kira")(bot, message)


class DCBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True

        super().__init__(
            command_prefix=get_prefix,
            intents=intents,
            help_command=None,
        )

    async def setup_hook(self):
        db.init_db()
        await self.load_extension("cogs.economy")
        await self.load_extension("cogs.shop")
        await self.load_extension("cogs.casino")
        await self.load_extension("cogs.admin")

        # Kalau GUILD_ID diisi di .env, slash command langsung muncul instan
        # di server itu (enak buat testing). Tanpa GUILD_ID, sync global
        # (bisa butuh sampai ~1 jam buat muncul di semua server).
        guild_id = os.getenv("GUILD_ID")
        if guild_id:
            guild = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            print(f"✅ {len(synced)} slash command di-sync ke guild {guild_id} (instan)")
        else:
            synced = await self.tree.sync()
            print(f"✅ {len(synced)} slash command di-sync global (bisa telat muncul ~1 jam)")

    async def on_ready(self):
        print(f"🤖 Bot online sebagai {self.user} (ID: {self.user.id})")
        print(f"📡 Prefix default: {config.COMMAND_PREFIX} | Slash: /")
        if config.ADMIN_IDS:
            print(f"🔧 Admin IDs: {config.ADMIN_IDS}")
        await self.change_presence(
            activity=discord.Game(name="/bantuan | Ekonomi & Casino")
        )

    async def on_command_error(self, ctx: commands.Context, error: commands.CommandError):
        # Ini nangkep error dari prefix command DAN hybrid command (termasuk yang
        # dipanggil lewat slash), jadi cukup 1 tempat buat handle semua.
        error = getattr(error, "original", error)

        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.CheckFailure):
            await ctx.send("❌ Kamu tidak punya izin untuk command ini.")
            return
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(f"❌ Argumen `{error.param.name}` belum diisi. Cek `/bantuan` buat formatnya.")
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send(f"❌ User `{error.argument}` tidak ditemukan di server ini.")
            return
        if isinstance(error, commands.BadArgument):
            await ctx.send(f"❌ Format argumen salah: {error}")
            return
        if isinstance(error, commands.CommandOnCooldown):
            await ctx.send(f"⏳ Tunggu **{error.retry_after:.0f} detik** lagi.")
            return
        if isinstance(error, commands.NoPrivateMessage):
            await ctx.send("❌ Command ini cuma bisa dipakai di server, bukan DM.")
            return

        print(f"⚠️ Unhandled command error di '{ctx.command}': {error!r}")
        try:
            await ctx.send("❌ Ada error pas menjalankan command ini. Coba lagi, atau hubungi admin.")
        except discord.HTTPException:
            pass


def main():
    if not config.DISCORD_TOKEN:
        print("❌ DISCORD_TOKEN tidak ditemukan!")
        print("Buat file .env dan isi DISCORD_TOKEN=token_bot_kamu")
        return

    bot = DCBot()

    @bot.tree.error
    async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
        # Fallback buat error yang kejadian SEBELUM hybrid command sempat jalan
        # (misal: interaction check gagal di level app_commands, bukan di ext.commands).
        error = getattr(error, "original", error)
        msg = "❌ Ada error pas menjalankan command ini."
        if isinstance(error, app_commands.MissingPermissions):
            msg = "❌ Kamu tidak punya izin untuk command ini."
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg = f"⏳ Tunggu **{error.retry_after:.0f} detik** lagi."

        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except discord.HTTPException:
            pass
        print(f"⚠️ Unhandled app command error: {error!r}")

    bot.run(config.DISCORD_TOKEN)


if __name__ == "__main__":
    main()
