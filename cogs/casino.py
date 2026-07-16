import asyncio
import random

import discord
from discord import app_commands
from discord.ext import commands

import config
import database as db


def get_lucky_bonus(user: dict) -> float:
    boosts = user.get("active_boosts", {})
    if boosts.get("lucky", 0) > 0:
        return boosts.get("lucky_value", 0.10)
    return 0.0


def consume_lucky(user: dict) -> dict:
    boosts = user.get("active_boosts", {}).copy()
    if boosts.get("lucky", 0) > 0:
        boosts["lucky"] -= 1
        if boosts["lucky"] <= 0:
            boosts.pop("lucky", None)
            boosts.pop("lucky_value", None)
    return boosts


class BlackjackView(discord.ui.View):
    def __init__(self, cog: "Casino", user_id: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.user_id = user_id

    @discord.ui.button(label="🃏 Ambil kartu", style=discord.ButtonStyle.success, emoji="🃏")
    async def hit_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("❌ Tombol ini milik game orang lain.", ephemeral=True)
            return
        await self.cog._handle_blackjack_button(interaction, "hit")

    @discord.ui.button(label="🛑 Stand", style=discord.ButtonStyle.danger, emoji="🛑")
    async def stand_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("❌ Tombol ini milik game orang lain.", ephemeral=True)
            return
        await self.cog._handle_blackjack_button(interaction, "stand")


class Casino(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.active_blackjack: dict[int, dict] = {}

    def _validate_bet(self, user: dict, bet: int) -> str | None:
        if bet <= 0:
            return "❌ Taruhan harus lebih dari 0."
        if user["balance"] < bet:
            return f"❌ Saldo tidak cukup. Kamu punya **{user['balance']:,}** 🪙"
        return None

    def _resolve_bet_value(self, user: dict, bet_input: str, max_all: int | None = None) -> tuple[int | None, str | None]:
        raw = str(bet_input).strip().lower()
        if raw in ("all", "semua", "a"):
            balance = int(user["balance"])
            if balance <= 0:
                return None, "❌ Saldo kamu kosong."
            if max_all is not None:
                return min(balance, max_all), None
            return balance, None

        try:
            bet_amount = int(raw)
        except ValueError:
            return None, "❌ Gunakan angka, atau `all`/`semua`."
        return bet_amount, None

    async def _animate_slot_result(self, ctx, final_embed: discord.Embed):
        message = await ctx.send(embed=discord.Embed(
            title="🎰 SLOT MACHINE",
            description="🎰 Menggulung reel...",
            color=discord.Color.blurple(),
        ))
        for _ in range(8):
            spinner = [random.choice(config.SLOT_SYMBOLS) for _ in range(3)]
            embed = discord.Embed(title="🎰 SLOT MACHINE", color=discord.Color.blurple())
            embed.description = f"🎲 Memutar...\n```\n[ {spinner[0]} | {spinner[1]} | {spinner[2]} ]\n```"
            await message.edit(embed=embed)
            await asyncio.sleep(0.10)
        await message.edit(embed=final_embed)

    async def _animate_coinflip_result(self, ctx, final_embed: discord.Embed):
        message = await ctx.send("🪙 Menggulingkan koin...")
        for frame in ["🪙", "🔄", "🪙", "🔄", "🪙", "🔄"]:
            await message.edit(content=f"{frame} Menggulingkan koin...")
            await asyncio.sleep(0.15)
        await message.edit(content=None, embed=final_embed)

    def _build_blackjack_embed(self, game: dict, hide_first: bool = False, footer: str = "🃏 klik tombol di bawah"):
        player_val = self._hand_value(game["player"])
        embed = discord.Embed(title="🃏 BLACKJACK", color=discord.Color.dark_gold())
        embed.add_field(name=f"Kartumu ({player_val})", value=self._format_hand(game["player"]), inline=False)
        dealer_text = self._format_hand(game["dealer"], hide_first=hide_first)
        dealer_label = f"Dealer ({'?' if hide_first else self._hand_value(game['dealer'])})"
        embed.add_field(name=dealer_label, value=dealer_text, inline=False)
        embed.add_field(name="Taruhan", value=f"{game['bet']:,} 🪙", inline=True)
        embed.set_footer(text=footer)
        return embed

    async def _animate_blackjack_deal(self, ctx, game: dict):
        message = await ctx.send(embed=discord.Embed(title="🃏 BLACKJACK", description="🃏 Mengocok kartu dan membagikan...", color=discord.Color.dark_gold()))
        for text in ["🃏 Mengocok kartu...", "🎴 Membagikan kartu pertama...", "🎴 Membagikan kartu kedua...", "✨ Kartu siap!"]:
            await message.edit(embed=discord.Embed(title="🃏 BLACKJACK", description=text, color=discord.Color.dark_gold()))
            await asyncio.sleep(0.35)
        view = BlackjackView(self, ctx.author.id)
        embed = self._build_blackjack_embed(game, hide_first=True, footer="🃏 klik tombol di bawah")
        await message.edit(embed=embed, view=view)
        game["message_id"] = message.id
        return message

    async def _handle_blackjack_button(self, interaction: discord.Interaction, action: str):
        game = self.active_blackjack.get(interaction.user.id)
        if not game or game.get("message_id") != interaction.message.id:
            await interaction.response.send_message("❌ Game blackjack ini sudah selesai atau bukan milikmu.", ephemeral=True)
            return
        await interaction.response.defer()
        if action == "hit":
            game["player"].append(game["deck"].pop())
            player_val = self._hand_value(game["player"])
            if player_val > 21:
                await self._resolve_blackjack(interaction, bust=True)
                return
            embed = self._build_blackjack_embed(game, hide_first=True, footer="🃏 klik tombol di bawah")
            view = BlackjackView(self, interaction.user.id)
            await interaction.message.edit(embed=embed, view=view)
            return
        await self._resolve_blackjack(interaction)

    @commands.hybrid_command(name="slot", aliases=["slots"])
    @app_commands.describe(bet="Jumlah taruhan (angka atau all/semua)")
    async def slot(self, ctx: commands.Context, bet: str):
        """Main mesin slot dengan animasi."""
        user = db.get_user(ctx.author.id)
        bet_amount, error = self._resolve_bet_value(user, bet)
        if error:
            await ctx.send(error)
            return

        error = self._validate_bet(user, bet_amount)
        if error:
            await ctx.send(error)
            return

        lucky = get_lucky_bonus(user)
        symbols = config.SLOT_SYMBOLS

        if lucky > 0 and random.random() < lucky:
            symbol = random.choice(["💎", "7️⃣"])
            reels = [symbol, symbol, symbol]
        else:
            reels = [random.choice(symbols) for _ in range(3)]

        combo = "".join(reels)
        payout_mult = 0

        if combo in config.SLOT_PAYOUTS:
            payout_mult = config.SLOT_PAYOUTS[combo]
        elif reels[0] == reels[1] or reels[1] == reels[2]:
            payout_mult = 0.5

        winnings = int(bet_amount * payout_mult) if payout_mult > 0 else 0
        net = winnings - bet_amount

        boosts = consume_lucky(user) if lucky > 0 else user["active_boosts"]
        db.update_user(ctx.author.id, active_boosts=boosts)

        if net >= 0:
            db.add_balance(ctx.author.id, net, "slot_win", f"Slot: {combo}")
            result = "🎉 MENANG!" if net > 0 else "😐 BREAK EVEN"
            color = discord.Color.green()
        else:
            db.add_balance(ctx.author.id, net, "slot_lose", f"Slot: {combo}")
            result = "💀 KALAH!"
            color = discord.Color.red()

        user = db.get_user(ctx.author.id)
        embed = discord.Embed(title="🎰 SLOT MACHINE", color=color)
        embed.description = f"```\n[ {reels[0]} | {reels[1]} | {reels[2]} ]\n```"
        embed.add_field(name="Hasil", value=result, inline=True)
        embed.add_field(name="Taruhan", value=f"{bet_amount:,} 🪙", inline=True)
        if winnings > 0:
            embed.add_field(name="Kemenangan", value=f"+{winnings:,} 🪙", inline=True)
        embed.add_field(name="Saldo", value=f"{user['balance']:,} 🪙", inline=False)
        await self._animate_slot_result(ctx, embed)

    @commands.hybrid_command(name="coinflip", aliases=["cf", "koin"])
    @app_commands.describe(bet="Jumlah taruhan (angka atau all/semua)")
    async def coinflip(self, ctx: commands.Context, bet: str, choice: str):
        """Lempar koin — pilih kepala atau ekor dengan animasi."""
        user = db.get_user(ctx.author.id)
        bet_amount, error = self._resolve_bet_value(user, bet)
        if error:
            await ctx.send(error)
            return

        error = self._validate_bet(user, bet_amount)
        if error:
            await ctx.send(error)
            return

        choice = choice.lower()
        if choice in ("kepala", "head", "h", "k"):
            player_choice = "kepala"
        elif choice in ("ekor", "tail", "t", "e"):
            player_choice = "ekor"
        else:
            await ctx.send("❌ Pilih **kepala** atau **ekor**.")
            return

        lucky = get_lucky_bonus(user)
        result = random.choice(["kepala", "ekor"])
        if lucky > 0 and random.random() < lucky:
            result = player_choice

        emoji = "🪙" if result == "kepala" else "🦅"
        boosts = consume_lucky(user) if lucky > 0 else user["active_boosts"]
        db.update_user(ctx.author.id, active_boosts=boosts)

        if result == player_choice:
            db.add_balance(ctx.author.id, bet_amount, "coinflip_win", f"Coinflip: {result}")
            title = "🎉 MENANG!"
            color = discord.Color.green()
            msg = f"{emoji} **{result.upper()}**!\n🎉 Kamu menang **{bet_amount:,}** 🪙!"
        else:
            db.add_balance(ctx.author.id, -bet_amount, "coinflip_lose", f"Coinflip: {result}")
            title = "💀 KALAH!"
            color = discord.Color.red()
            msg = f"{emoji} **{result.upper()}**!\n💀 Kamu kalah **{bet_amount:,}** 🪙!"

        user = db.get_user(ctx.author.id)
        embed = discord.Embed(title=title, color=color)
        embed.description = msg
        embed.add_field(name="Pilihanmu", value=player_choice.capitalize(), inline=True)
        embed.add_field(name="Saldo", value=f"{user['balance']:,} 🪙", inline=True)
        await self._animate_coinflip_result(ctx, embed)

    @commands.hybrid_command(name="roulette", aliases=["roul", "rl"])
    @app_commands.describe(
        bet="Jumlah taruhan (angka atau all/semua)",
        pilihan="merah / hitam / hijau / atau angka 0-36",
    )
    async def roulette(self, ctx: commands.Context, bet: str, pilihan: str):
        """Main roulette — taruhan merah, hitam, hijau, atau angka."""
        user = db.get_user(ctx.author.id)
        bet_amount, error = self._resolve_bet_value(user, bet)
        if error:
            await ctx.send(error)
            return

        error = self._validate_bet(user, bet_amount)
        if error:
            await ctx.send(error)
            return

        pilihan = pilihan.lower().strip()
        bet_type = None
        bet_number = None

        if pilihan in ("merah", "red", "r"):
            bet_type = "red"
        elif pilihan in ("hitam", "black", "b"):
            bet_type = "black"
        elif pilihan in ("hijau", "green", "g", "0"):
            bet_type = "green"
        else:
            try:
                num = int(pilihan)
                if 0 <= num <= 36:
                    bet_number = num
                    bet_type = "number"
                else:
                    await ctx.send("❌ Angka harus 0-36, atau pilih merah/hitam/hijau.")
                    return
            except ValueError:
                await ctx.send("❌ Pilihan: **merah**, **hitam**, **hijau**, atau angka **0-36**.")
                return

        lucky = get_lucky_bonus(user)
        result = random.randint(0, 36)

        if lucky > 0 and random.random() < lucky:
            if bet_type == "number":
                result = bet_number
            elif bet_type == "green":
                result = 0
            elif bet_type == "red":
                result = random.choice(list(config.ROULETTE_RED))
            elif bet_type == "black":
                result = random.choice(list(config.ROULETTE_BLACK))

        if result == 0:
            color_name = "hijau"
            color_emoji = "🟢"
        elif result in config.ROULETTE_RED:
            color_name = "merah"
            color_emoji = "🔴"
        else:
            color_name = "hitam"
            color_emoji = "⚫"

        won = False
        multiplier = 0

        if bet_type == "number" and result == bet_number:
            won = True
            multiplier = 36
        elif bet_type == "green" and result == 0:
            won = True
            multiplier = 14
        elif bet_type == "red" and result in config.ROULETTE_RED:
            won = True
            multiplier = 2
        elif bet_type == "black" and result in config.ROULETTE_BLACK:
            won = True
            multiplier = 2

        boosts = consume_lucky(user) if lucky > 0 else user["active_boosts"]
        db.update_user(ctx.author.id, active_boosts=boosts)

        if won:
            winnings = int(bet_amount * multiplier) - bet_amount
            db.add_balance(ctx.author.id, winnings, "roulette_win", f"Roulette {result}")
            outcome = f"🎉 MENANG x{multiplier}! +**{winnings + bet_amount:,}** 🪙"
            embed_color = discord.Color.green()
        else:
            db.add_balance(ctx.author.id, -bet_amount, "roulette_lose", f"Roulette {result}")
            outcome = f"💀 KALAH! -**{bet_amount:,}** 🪙"
            embed_color = discord.Color.red()

        user = db.get_user(ctx.author.id)
        embed = discord.Embed(title="🎡 ROULETTE", color=embed_color)
        embed.description = f"{color_emoji} Angka **{result}** ({color_name})"
        embed.add_field(name="Taruhanmu", value=pilihan, inline=True)
        embed.add_field(name="Hasil", value=outcome, inline=True)
        embed.add_field(name="Saldo", value=f"{user['balance']:,} 🪙", inline=False)
        await ctx.send(embed=embed)

    SUITS = ["♠", "♥", "♦", "♣"]
    RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]

    def _new_deck(self) -> list[str]:
        deck = [f"{rank}{suit}" for suit in self.SUITS for rank in self.RANKS]
        random.shuffle(deck)
        return deck

    def _card_value(self, card: str) -> int:
        rank = card[:-1]
        if rank in ("J", "Q", "K"):
            return 10
        if rank == "A":
            return 11
        return int(rank)

    def _hand_value(self, hand: list[str]) -> int:
        total = sum(self._card_value(c) for c in hand)
        aces = sum(1 for c in hand if c[:-1] == "A")
        while total > 21 and aces > 0:
            total -= 10
            aces -= 1
        return total

    def _format_hand(self, hand: list[str], hide_first: bool = False) -> str:
        if hide_first and hand:
            return f"🂠 {', '.join(hand[1:])}"
        return ", ".join(hand)

    @commands.hybrid_command(name="blackjack", aliases=["bj", "21"])
    async def blackjack(self, ctx: commands.Context, bet: str):
        """Main blackjack dengan tombol interaktif."""
        user = db.get_user(ctx.author.id)
        bet_amount, error = self._resolve_bet_value(user, bet, max_all=250000)
        if error:
            await ctx.send(error)
            return

        error = self._validate_bet(user, bet_amount)
        if error:
            await ctx.send(error)
            return

        if ctx.author.id in self.active_blackjack:
            await ctx.send("❌ Kamu sudah punya game blackjack aktif! Klik tombol di pesan sebelumnya.")
            return

        deck = self._new_deck()
        player_hand = [deck.pop(), deck.pop()]
        dealer_hand = [deck.pop(), deck.pop()]
        game = {"deck": deck, "player": player_hand, "dealer": dealer_hand, "bet": bet_amount, "channel_id": ctx.channel.id}
        self.active_blackjack[ctx.author.id] = game

        player_val = self._hand_value(player_hand)
        if player_val == 21:
            await self._resolve_blackjack(ctx, natural=True)
            return

        await self._animate_blackjack_deal(ctx, game)

    @commands.hybrid_command(name="hit")
    async def hit(self, ctx: commands.Context):
        """Ambil kartu di blackjack."""
        game = self.active_blackjack.get(ctx.author.id)
        if not game or game["channel_id"] != ctx.channel.id:
            await ctx.send("❌ Tidak ada game blackjack aktif.")
            return

        game["player"].append(game["deck"].pop())
        player_val = self._hand_value(game["player"])
        if player_val > 21:
            await self._resolve_blackjack(ctx, bust=True)
            return
        embed = self._build_blackjack_embed(game, hide_first=True, footer="🃏 /hit | /stand")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="stand", aliases=["stay"])
    async def stand(self, ctx: commands.Context):
        """Berhenti di blackjack."""
        game = self.active_blackjack.get(ctx.author.id)
        if not game or game["channel_id"] != ctx.channel.id:
            await ctx.send("❌ Tidak ada game blackjack aktif.")
            return
        await self._resolve_blackjack(ctx)

    async def _resolve_blackjack(self, ctx, bust=False, natural=False):
        if isinstance(ctx, discord.Interaction):
            user_id = ctx.user.id
            message = ctx.message
            target_ctx = None
        else:
            user_id = ctx.author.id
            message = None
            target_ctx = ctx

        game = self.active_blackjack.pop(user_id, None)
        if not game:
            return

        bet = game["bet"]
        player_hand = game["player"]
        dealer_hand = game["dealer"]
        player_val = self._hand_value(player_hand)
        if not bust:
            while self._hand_value(dealer_hand) < 17:
                dealer_hand.append(game["deck"].pop())
        dealer_val = self._hand_value(dealer_hand)

        if bust:
            outcome = "bust"
            winnings = -bet
            result_text = f"💀 BUST! ({player_val}) Kamu kalah **{bet:,}** 🪙"
            color = discord.Color.red()
        elif natural and player_val == 21:
            outcome = "blackjack"
            winnings = int(bet * 1.5)
            result_text = f"🎉 BLACKJACK! Kamu menang **{winnings:,}** 🪙"
            color = discord.Color.gold()
        elif dealer_val > 21:
            outcome = "dealer_bust"
            winnings = bet
            result_text = f"🎉 Dealer bust ({dealer_val})! Kamu menang **{bet:,}** 🪙"
            color = discord.Color.green()
        elif player_val > dealer_val:
            outcome = "win"
            winnings = bet
            result_text = f"🎉 Kamu menang! ({player_val} vs {dealer_val}) +**{bet:,}** 🪙"
            color = discord.Color.green()
        elif player_val < dealer_val:
            outcome = "lose"
            winnings = -bet
            result_text = f"💀 Kamu kalah! ({player_val} vs {dealer_val}) -**{bet:,}** 🪙"
            color = discord.Color.red()
        else:
            outcome = "push"
            winnings = 0
            result_text = f"😐 Seri! ({player_val} vs {dealer_val}) Taruhan dikembalikan."
            color = discord.Color.light_grey()

        if winnings != 0:
            db.add_balance(user_id, winnings, f"blackjack_{outcome}", "Blackjack")

        user = db.get_user(user_id)
        embed = discord.Embed(title="🃏 BLACKJACK — HASIL", color=color)
        embed.add_field(name=f"Kartumu ({player_val})", value=self._format_hand(player_hand), inline=False)
        embed.add_field(name=f"Dealer ({dealer_val})", value=self._format_hand(dealer_hand), inline=False)
        embed.description = result_text
        embed.add_field(name="Saldo", value=f"{user['balance']:,} 🪙", inline=False)
        if isinstance(ctx, discord.Interaction):
            view = BlackjackView(self, user_id)
            for child in view.children:
                child.disabled = True
            await message.edit(embed=embed, view=view)
        else:
            await target_ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Casino(bot))
