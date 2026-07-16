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

    @commands.hybrid_command(name="slot", aliases=["slots"])
    async def slot(self, ctx: commands.Context, bet: int):
        """Main mesin slot."""
        user = db.get_user(ctx.author.id)
        error = self._validate_bet(user, bet)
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

        winnings = int(bet * payout_mult) if payout_mult > 0 else 0
        net = winnings - bet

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
        embed.add_field(name="Taruhan", value=f"{bet:,} 🪙", inline=True)
        if winnings > 0:
            embed.add_field(name="Kemenangan", value=f"+{winnings:,} 🪙", inline=True)
        embed.add_field(name="Saldo", value=f"{user['balance']:,} 🪙", inline=False)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="coinflip", aliases=["cf", "koin"])
    async def coinflip(self, ctx: commands.Context, bet: int, choice: str):
        """Lempar koin — pilih kepala atau ekor."""
        user = db.get_user(ctx.author.id)
        error = self._validate_bet(user, bet)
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
            db.add_balance(ctx.author.id, bet, "coinflip_win", f"Coinflip: {result}")
            msg = f"{emoji} **{result.upper()}**!\n🎉 Kamu menang **{bet:,}** 🪙!"
        else:
            db.add_balance(ctx.author.id, -bet, "coinflip_lose", f"Coinflip: {result}")
            msg = f"{emoji} **{result.upper()}**!\n💀 Kamu kalah **{bet:,}** 🪙!"

        user = db.get_user(ctx.author.id)
        msg += f"\n💰 Saldo: **{user['balance']:,}** 🪙"
        await ctx.send(msg)

    @commands.hybrid_command(name="roulette", aliases=["roul", "rl"])
    @app_commands.describe(
        bet="Jumlah taruhan",
        pilihan="merah / hitam / hijau / atau angka 0-36",
    )
    async def roulette(self, ctx: commands.Context, bet: int, pilihan: str):
        """Main roulette — taruhan merah, hitam, hijau, atau angka."""
        user = db.get_user(ctx.author.id)
        error = self._validate_bet(user, bet)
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
            winnings = int(bet * multiplier) - bet
            db.add_balance(ctx.author.id, winnings, "roulette_win", f"Roulette {result}")
            outcome = f"🎉 MENANG x{multiplier}! +**{winnings + bet:,}** 🪙"
            embed_color = discord.Color.green()
        else:
            db.add_balance(ctx.author.id, -bet, "roulette_lose", f"Roulette {result}")
            outcome = f"💀 KALAH! -**{bet:,}** 🪙"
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
    async def blackjack(self, ctx: commands.Context, bet: int):
        """Main blackjack."""
        user = db.get_user(ctx.author.id)
        error = self._validate_bet(user, bet)
        if error:
            await ctx.send(error)
            return

        if ctx.author.id in self.active_blackjack:
            await ctx.send("❌ Kamu sudah punya game blackjack aktif! Gunakan `/hit` atau `/stand`.")
            return

        deck = self._new_deck()
        player_hand = [deck.pop(), deck.pop()]
        dealer_hand = [deck.pop(), deck.pop()]

        self.active_blackjack[ctx.author.id] = {
            "deck": deck,
            "player": player_hand,
            "dealer": dealer_hand,
            "bet": bet,
            "channel_id": ctx.channel.id,
        }

        player_val = self._hand_value(player_hand)

        if player_val == 21:
            await self._resolve_blackjack(ctx, natural=True)
            return

        embed = discord.Embed(title="🃏 BLACKJACK", color=discord.Color.dark_gold())
        embed.add_field(
            name=f"Kartumu ({player_val})",
            value=self._format_hand(player_hand),
            inline=False,
        )
        embed.add_field(
            name="Dealer",
            value=self._format_hand(dealer_hand, hide_first=True),
            inline=False,
        )
        embed.add_field(name="Taruhan", value=f"{bet:,} 🪙", inline=True)
        embed.set_footer(text="Gunakan /hit atau /stand")
        await ctx.send(embed=embed)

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

        embed = discord.Embed(title="🃏 BLACKJACK", color=discord.Color.dark_gold())
        embed.add_field(
            name=f"Kartumu ({player_val})",
            value=self._format_hand(game["player"]),
            inline=False,
        )
        embed.add_field(
            name="Dealer",
            value=self._format_hand(game["dealer"], hide_first=True),
            inline=False,
        )
        embed.set_footer(text="/hit | /stand")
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
        game = self.active_blackjack.pop(ctx.author.id, None)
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
            db.add_balance(ctx.author.id, winnings, f"blackjack_{outcome}", "Blackjack")

        user = db.get_user(ctx.author.id)
        embed = discord.Embed(title="🃏 BLACKJACK — HASIL", color=color)
        embed.add_field(
            name=f"Kartumu ({player_val})",
            value=self._format_hand(player_hand),
            inline=False,
        )
        embed.add_field(
            name=f"Dealer ({dealer_val})",
            value=self._format_hand(dealer_hand),
            inline=False,
        )
        embed.description = result_text
        embed.add_field(name="Saldo", value=f"{user['balance']:,} 🪙", inline=False)
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Casino(bot))
