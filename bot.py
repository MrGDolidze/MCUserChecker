import discord
import aiohttp
import asyncio
import itertools
import random
import string
from discord.ext import commands

# ── Config ──────────────────────────────────────────────────────────────────
PREFIX = "?"
MOJANG_API = "https://api.mojang.com/users/profiles/minecraft/{}"

# Minecraft-valid characters (letters, digits, underscore)
MC_CHARS = string.ascii_lowercase + string.digits + "_"

# How many random names to try per ?usercheck letters call (scanning mode)
SCAN_SAMPLE = 200   # raises/lowers API calls per command
MAX_RESULTS  = 10   # stop reporting after this many available names found

# Rate-limit: Mojang allows ~600 req/10 min → ~1 req/sec is safe
REQUEST_DELAY = 1.1  # seconds between each API call

# ── Bot setup ────────────────────────────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)


# ── Helpers ──────────────────────────────────────────────────────────────────
async def check_username(session: aiohttp.ClientSession, username: str) -> bool | None:
    """
    Returns:
        True  → username IS taken (profile found)
        False → username is NOT taken (404)
        None  → API error / rate-limited
    """
    try:
        async with session.get(MOJANG_API.format(username), timeout=aiohttp.ClientTimeout(total=5)) as r:
            if r.status == 200:
                return True
            elif r.status == 404:
                return False
            else:
                return None
    except Exception:
        return None


def generate_names(length: int, sample: int) -> list[str]:
    """
    If the total combinations <= sample, return ALL of them.
    Otherwise return a random sample.
    """
    total = len(MC_CHARS) ** length
    if total <= sample:
        return ["".join(p) for p in itertools.product(MC_CHARS, repeat=length)]
    return ["".join(random.choices(MC_CHARS, k=length)) for _ in range(sample)]


# ── Commands ──────────────────────────────────────────────────────────────────
@bot.command(name="usercheck")
async def usercheck(ctx, *args):
    """
    ?usercheck <username>          — check one specific username
    ?usercheck letters <len>       — scan that exact length  (e.g. 4)
    ?usercheck letters <min> <max> — scan a length range     (e.g. 2 4)
    """

    # ── no arguments ──────────────────────────────────────────────────────────
    if not args:
        embed = discord.Embed(
            title="❓ How to use ?usercheck",
            color=discord.Color.blurple()
        )
        embed.add_field(
            name="Check a single username",
            value="`?usercheck <username>`\nExample: `?usercheck Notch`",
            inline=False
        )
        embed.add_field(
            name="Scan by length",
            value=(
                "`?usercheck letters <length>` — exact length\n"
                "`?usercheck letters <min> <max>` — length range\n"
                "Example: `?usercheck letters 3` or `?usercheck letters 2 4`"
            ),
            inline=False
        )
        await ctx.send(embed=embed)
        return

    # ── letters / range mode ──────────────────────────────────────────────────
    if args[0].lower() == "letters":
        remaining = args[1:]

        # parse lengths
        try:
            if len(remaining) == 1:
                min_len = max_len = int(remaining[0])
            elif len(remaining) == 2:
                min_len, max_len = int(remaining[0]), int(remaining[1])
            else:
                raise ValueError
        except (ValueError, IndexError):
            await ctx.send("⚠️ Usage: `?usercheck letters <length>` or `?usercheck letters <min> <max>`")
            return

        # sanity-check lengths
        if not (1 <= min_len <= max_len <= 16):
            await ctx.send("⚠️ Lengths must be between **1** and **16**, and min ≤ max.")
            return

        # collect names to check across all lengths in range
        all_names = []
        for length in range(min_len, max_len + 1):
            all_names.extend(generate_names(length, SCAN_SAMPLE))

        random.shuffle(all_names)

        embed = discord.Embed(
            title=f"🔍 Scanning usernames — length {min_len}" + (f"–{max_len}" if min_len != max_len else ""),
            description=(
                f"Checking up to **{len(all_names)}** names · "
                f"stopping after **{MAX_RESULTS}** available found.\n"
                f"*(This may take a while — respecting Mojang rate limits)*"
            ),
            color=discord.Color.orange()
        )
        msg = await ctx.send(embed=embed)

        available = []
        checked   = 0

        async with aiohttp.ClientSession() as session:
            for name in all_names:
                result = await check_username(session, name)
                checked += 1

                if result is False:          # ✅ not taken!
                    available.append(name)
                    if len(available) >= MAX_RESULTS:
                        break

                await asyncio.sleep(REQUEST_DELAY)

                # live progress update every 10 checks
                if checked % 10 == 0:
                    embed.description = (
                        f"Checked **{checked}/{len(all_names)}** · "
                        f"Found **{len(available)}** available so far…"
                    )
                    await msg.edit(embed=embed)

        # ── Final result ──────────────────────────────────────────────────────
        if available:
            result_embed = discord.Embed(
                title=f"✅ Available Minecraft Usernames (length {min_len}" + (f"–{max_len})" if min_len != max_len else ")"),
                description="\n".join(f"• `{n}`" for n in available),
                color=discord.Color.green()
            )
            result_embed.set_footer(text=f"Checked {checked} names · Stopped after {MAX_RESULTS} results")
        else:
            result_embed = discord.Embed(
                title="😔 No available usernames found",
                description=f"Checked **{checked}** names — all were taken or errored.",
                color=discord.Color.red()
            )

        await msg.edit(embed=result_embed)
        return

    # ── single username mode ───────────────────────────────────────────────────
    username = args[0]

    # Minecraft username rules: 3–16 chars, only letters/digits/underscore
    if not (3 <= len(username) <= 16 and all(c in MC_CHARS for c in username.lower())):
        await ctx.send(
            f"⚠️ **`{username}`** is not a valid Minecraft username.\n"
            "Usernames must be **3–16 characters** using only letters, digits, or underscores."
        )
        return

    async with aiohttp.ClientSession() as session:
        checking_msg = await ctx.send(f"🔎 Checking `{username}`…")
        result = await check_username(session, username)

    if result is True:
        embed = discord.Embed(
            title="❌ Username Taken",
            description=f"**`{username}`** is already registered to a Minecraft account.",
            color=discord.Color.red()
        )
    elif result is False:
        embed = discord.Embed(
            title="✅ Username Available!",
            description=f"**`{username}`** is **not** taken — it's free to use!",
            color=discord.Color.green()
        )
    else:
        embed = discord.Embed(
            title="⚠️ API Error",
            description="Could not reach the Mojang API. Try again in a moment.",
            color=discord.Color.yellow()
        )

    await checking_msg.edit(content=None, embed=embed)


@bot.command(name="help")
async def help_cmd(ctx):
    embed = discord.Embed(
        title="📖 Minecraft Username Checker — Commands",
        color=discord.Color.blurple()
    )
    embed.add_field(
        name="`?usercheck <username>`",
        value="Check if a specific Minecraft username is available.\nExample: `?usercheck Notch`",
        inline=False
    )
    embed.add_field(
        name="`?usercheck letters <length>`",
        value="Scan for available usernames of an exact length.\nExample: `?usercheck letters 4`",
        inline=False
    )
    embed.add_field(
        name="`?usercheck letters <min> <max>`",
        value="Scan for available usernames within a length range.\nExample: `?usercheck letters 2 4`",
        inline=False
    )
    embed.set_footer(text="Powered by the Mojang API")
    await ctx.send(embed=embed)


# ── Run ───────────────────────────────────────────────────────────────────────
@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user} ({bot.user.id})")
    await bot.change_presence(activity=discord.Game("?usercheck <name>"))


if __name__ == "__main__":
    import os
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("Set the DISCORD_TOKEN environment variable before running.")
    bot.run(token)
