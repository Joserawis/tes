import discord
from discord.ext import commands

import config
import database as db
from utils import calc_job_level, get_job


class Shop(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="toko", aliases=["shop", "store"])
    async def toko(self, ctx: commands.Context):
        """Lihat daftar barang di toko."""
        embed = discord.Embed(
            title="🛒 Toko DCBot",
            description="Gunakan `/beli <item>` atau `!beli <item>` untuk membeli.",
            color=discord.Color.green(),
        )

        for item_id, item in config.SHOP_ITEMS.items():
            embed.add_field(
                name=f"{item['emoji']} {item['name']} — {item['price']:,} 🪙",
                value=f"{item['description']}\n`{item_id}`",
                inline=False,
            )

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="beli", aliases=["buy"])
    async def beli(self, ctx: commands.Context, item_id: str):
        """Beli item dari toko."""
        item_id = item_id.lower()
        if item_id not in config.SHOP_ITEMS:
            await ctx.send(
                f"❌ Item tidak ditemukan. Gunakan `/toko` untuk melihat daftar.\n"
                f"Item: {', '.join(config.SHOP_ITEMS.keys())}"
            )
            return

        item = config.SHOP_ITEMS[item_id]
        user = db.get_user(ctx.author.id)

        if user["balance"] < item["price"]:
            await ctx.send(
                f"❌ Uang tidak cukup! Butuh **{item['price']:,}** 🪙, "
                f"kamu punya **{user['balance']:,}** 🪙"
            )
            return

        inventory = user["inventory"]
        inventory[item_id] = inventory.get(item_id, 0) + 1

        db.add_balance(ctx.author.id, -item["price"], "shop", f"Beli {item['name']}")
        db.update_user(ctx.author.id, inventory=inventory)

        await ctx.send(
            f"✅ Kamu membeli **{item['emoji']} {item['name']}**!\n"
            f"Gunakan `/pakai {item_id}` untuk mengaktifkan.\n"
            f"📦 Di inventory: **{inventory[item_id]}**"
        )

    @commands.hybrid_command(name="inventori", aliases=["inv", "inventory", "bag"])
    async def inventori(self, ctx: commands.Context):
        """Lihat inventory kamu."""
        user = db.get_user(ctx.author.id)
        inventory = user["inventory"]
        boosts = user["active_boosts"]

        embed = discord.Embed(
            title=f"📦 Inventory {ctx.author.display_name}",
            color=discord.Color.teal(),
        )

        if not inventory:
            embed.description = "Inventory kosong. Beli di `/toko`"
        else:
            lines = []
            for item_id, count in inventory.items():
                if item_id in config.SHOP_ITEMS:
                    item = config.SHOP_ITEMS[item_id]
                    lines.append(f"{item['emoji']} **{item['name']}** x{count}")
            embed.description = "\n".join(lines) if lines else "Inventory kosong."

        if boosts:
            active = []
            if boosts.get("work_boost", 0) > 0:
                active.append(f"⚡ Boost Kerja ({boosts['work_boost']}x tersisa)")
            if boosts.get("cooldown_reduce", 0) > 0:
                active.append(f"⏰ Cooldown Reduce ({boosts['cooldown_reduce']}x tersisa)")
            if boosts.get("lucky", 0) > 0:
                active.append(f"🍀 Lucky Charm ({boosts['lucky']}x tersisa)")
            if active:
                embed.add_field(name="Boost Aktif", value="\n".join(active), inline=False)

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="pakai", aliases=["use"])
    async def pakai(self, ctx: commands.Context, item_id: str):
        """Pakai item dari inventory."""
        item_id = item_id.lower()
        if item_id not in config.SHOP_ITEMS:
            await ctx.send("❌ Item tidak valid.")
            return

        user = db.get_user(ctx.author.id)
        inventory = user["inventory"]

        if inventory.get(item_id, 0) <= 0:
            await ctx.send("❌ Kamu tidak punya item ini.")
            return

        item = config.SHOP_ITEMS[item_id]
        boosts = user["active_boosts"].copy()

        if item["type"] == "work_boost_count":
            new_count = user["work_count"] + int(item["value"])
            new_level = calc_job_level(new_count)
            promoted = new_level > user["job_level"]

            inventory[item_id] -= 1
            if inventory[item_id] <= 0:
                del inventory[item_id]

            db.update_user(
                ctx.author.id,
                inventory=inventory,
                work_count=new_count,
                job_level=new_level,
            )

            msg = f"🎫 Kamu pakai **{item['name']}** → **+{item['value']}** hitungan kerja!"
            if promoted:
                job = get_job(new_level)
                msg += f"\n🎉 **PROMOSI!** Naik jadi **{job['emoji']} {job['name']}**!"
            await ctx.send(msg)
            return

        boost_map = {
            "work_boost": "work_boost",
            "cooldown_reduce": "cooldown_reduce",
            "lucky": "lucky",
        }

        boost_key = boost_map.get(item["type"])
        if boost_key:
            boosts[boost_key] = boosts.get(boost_key, 0) + item["uses"]
            boosts[f"{boost_key}_value"] = item["value"]

        inventory[item_id] -= 1
        if inventory[item_id] <= 0:
            del inventory[item_id]

        db.update_user(ctx.author.id, inventory=inventory, active_boosts=boosts)

        await ctx.send(
            f"✅ **{item['emoji']} {item['name']}** diaktifkan!\n"
            f"{item['description']}"
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Shop(bot))
