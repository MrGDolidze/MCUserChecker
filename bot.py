import discord
import aiohttp
import asyncio
import itertools
import random
import string
from discord.ext import commands

# ── Config ───────────────────────────────────────────────────────────────────
PREFIX       = "?"
MOJANG_API   = "https://api.mojang.com/users/profiles/minecraft/{}"
MC_CHARS     = string.ascii_lowercase + string.digits + "_"

SCAN_SAMPLE  = 1000   # how many names to check per ?usercheck letters call
MAX_RESULTS  = 20     # stop after finding this many available names
CONCURRENCY  = 10     # how many requests to fire at the same time
REQUEST_DELAY = 0.05  # tiny delay between batches (seconds)

# ── Bot setup ─────────────────────────────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)


# ── Helpers ───────────────────────────────────────────────────────────────────
async def check_username(session, username, semaphore):
    async with semaphore:
        try:
            async with session.get(
                MOJANG_API.format(username),
                timeout=aiohttp.ClientTimeout(total=5)
            ) as r:
                if r.status == 200:
                    return username, True
                elif r.status == 404:
                    return username, False
                elif r.status == 429:
                    await asyncio.sleep(2)
                    return username, None
                else:
                    return username, None
        except Exception:
            return username, None


async def check_batch(names, progress_callback=None):
    semaphore = asyncio.Semaphore(CONCURRENCY)
    available = []
    checked   = 0
    connector = aiohttp.TCPConnector(limit=CONCURRENCY)
    async with aiohttp.ClientSession(connector=connector) as session:
        chunk_size = CONCURRENCY * 2
        for i in range(0, len(names), chunk_size):
            chunk = names[i:i + chunk_size]
            tasks = [check_username(session, n, semaphore) for n in chunk]
            results = await asyncio.gather(*tasks)
            for name, status in results:
                checked += 1
                if status is False:
                    available.append(name)
            if progress_callback:
                await progress_callback(checked, len(available))
            if len(available) >= MAX_RESULTS:
                break
            await asyncio.sleep(REQUEST_DELAY)
    return available


def generate_names(min_len, max_len, sample):
    all_names = []
    for length in range(min_len, max_len + 1):
        total = len(MC_CHARS) ** length
        if total <= sample:
            all_names += ["".join(p) for p in itertools.product(MC_CHARS, repeat=length)]
        else:
            all_names += ["".join(random.choices(MC_CHARS, k=length)) for _ in range(sample)]
    random.shuffle(all_names)
    return all_names


# ── Commands ──────────────────────────────────────────────────────────────────
@bot.command(name="usercheck")
async def usercheck(ctx, *args):
    if not args:
        embed = discord.Embed(title="❓ How to use ?usercheck", color=discord.Color.blurple())
        embed.add_field(name="Single username", value="`?usercheck <username>`\nExample: `?usercheck Notch`", inline=False)
        embed.add_field(name="Scan by length",  value="`?usercheck letters <length>`\n`?usercheck letters <min> <max>`\nExample: `?usercheck letters 4` or `?usercheck letters 2 4`", inline=False)
        await ctx.send(embed=embed)
        return

    if args[0].lower() == "letters":
        remaining = args[1:]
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

        if not (1 <= min_len <= max_len <= 16):
            await ctx.send("⚠️ Lengths must be between **1** and **16**, and min ≤ max.")
            return

        names = generate_names(min_len, max_len, SCAN_SAMPLE)

        embed = discord.Embed(
            title=f"🔍 Scanning — length {min_len}" + (f"–{max_len}" if min_len != max_len else ""),
            description=f"Checking **{len(names)}** names · {CONCURRENCY} at a time · stopping after **{MAX_RESULTS}** found…",
            color=discord.Color.orange()
        )
        msg = await ctx.send(embed=embed)
        last_edit = [0]

        async def update_progress(checked, found):
            now = asyncio.get_event_loop().time()
            if now - last_edit[0] > 2:
                last_edit[0] = now
                embed.description = f"Checked **{checked}/{len(names)}** · Found **{found}** available so far…"
                await msg.edit(embed=embed)

        available = await check_batch(names, progress_callback=update_progress)

        if available:
            result_embed = discord.Embed(
                title=f"✅ Available Usernames (length {min_len}" + (f"–{max_len})" if min_len != max_len else ")"),
                description="\n".join(f"• `{n}`" for n in available),
                color=discord.Color.green()
            )
            result_embed.set_footer(text=f"Checked up to {len(names)} names · {CONCURRENCY} concurrent requests")
        else:
            result_embed = discord.Embed(
                title="😔 No available usernames found",
                description=f"Checked **{len(names)}** names — all taken or errored.",
                color=discord.Color.red()
            )
        await msg.edit(embed=result_embed)
        return

    # single username
    username = args[0]
    if not (3 <= len(username) <= 16 and all(c in MC_CHARS for c in username.lower())):
        await ctx.send(f"⚠️ **`{username}`** is not a valid Minecraft username.\nMust be **3–16 characters**: letters, digits, or underscores only.")
        return

    checking_msg = await ctx.send(f"🔎 Checking `{username}`…")
    semaphore = asyncio.Semaphore(1)
    async with aiohttp.ClientSession() as session:
        _, result = await check_username(session, username, semaphore)

    if result is True:
        embed = discord.Embed(title="❌ Username Taken", description=f"**`{username}`** is already registered.", color=discord.Color.red())
    elif result is False:
        embed = discord.Embed(title="✅ Username Available!", description=f"**`{username}`** is free to use!", color=discord.Color.green())
    else:
        embed = discord.Embed(title="⚠️ API Error", description="Could not reach Mojang API. Try again.", color=discord.Color.yellow())
    await checking_msg.edit(content=None, embed=embed)


@bot.command(name="help")
async def help_cmd(ctx):
    embed = discord.Embed(title="📖 Commands", color=discord.Color.blurple())
    embed.add_field(name="`?usercheck <username>`",          value="Check one username", inline=False)
    embed.add_field(name="`?usercheck letters <length>`",    value="Scan exact length — e.g. `?usercheck letters 4`", inline=False)
    embed.add_field(name="`?usercheck letters <min> <max>`", value="Scan a range — e.g. `?usercheck letters 2 4`", inline=False)
    await ctx.send(embed=embed)


@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user} ({bot.user.id})")
    await bot.change_presence(activity=discord.Game("?usercheck <n>"))


if __name__ == "__main__":
    import os
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("Set the DISCORD_TOKEN environment variable before running.")
    bot.run(token)
