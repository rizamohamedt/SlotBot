# Slot Bot - A Discord bot for managing slots
# Made by Riza (https://github.com/rizamohamedt/SlotBot)
# Contact for help - https://discord.com/users/887532157747212370
# Create an issue in this repo for support: https://github.com/rizamohamedt/SlotBot/issues

import discord
from discord.ext import commands, tasks
from discord import app_commands
import datetime
from storage import load_json, save_json, reset_deadline
from functools import wraps
import os
import io
import sys
import json
from pathlib import Path
from typing import Literal

if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
import asyncio
import logging
import time
import secrets
import string
from colorama import Fore, Style

# ─── Logging Setup ───────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("slotbot.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("SlotBot")

# ─── Configuration ───────────────────────────────────────────────────────────
CONFIG_PATH = "config.json"
DATA_PATH = "data.json"
PINGCOUNT_PATH = "pingcount.json"
BLACKLIST_PATH = "blacklist.json"
HISTORY_PATH = "history.json"
TICKETS_PATH = "tickets.json"
REDEEMS_PATH = "redeems.json"


state_lock = asyncio.Lock()


def serialized(fn):
    """Serialize read/Discord API/write sequences within this bot process."""

    @wraps(fn)
    async def wrapped(*args, **kwargs):
        async with state_lock:
            return await fn(*args, **kwargs)

    return wrapped


try:
    config = load_json(CONFIG_PATH, default={})
except json.JSONDecodeError as exc:
    raise SystemExit(f"Invalid config.json at line {exc.lineno}, column {exc.colno}.") from None
if not isinstance(config, dict):
    raise SystemExit("config.json must contain a JSON object.")
for key in (
    "staffrole",
    "premiumeroleid",
    "guildid",
    "categoryid_1",
    "categoryid_2",
    "slot_role_id",
    "log_channel_id",
    "ticket_category_id",
    "default_ping_count",
    "ping_reset_hours",
    "reminder_hours",
    "trial_role_id",
    "trial_hours",
):
    if key in config and (not str(config[key]).isascii() or not str(config[key]).isdigit()):
        raise SystemExit(f"Set {key} in config.json to a nonnegative integer.")
if not isinstance(config.get("prefix", ","), str) or not 1 <= len(config.get("prefix", ",")) <= 12:
    raise SystemExit("Set prefix in config.json to 1–12 characters.")
REQUIRED_KEYS = [
    "prefix",
    "staffrole",
    "premiumeroleid",
    "guildid",
    "categoryid_1",
    "categoryid_2",
    "slot_role_id",
]
missing = [k for k in REQUIRED_KEYS if k not in config or config[k] in (None, "", 0, 123)]
if missing:
    logger.warning(f"config.json missing values for: {', '.join(missing)}")

TOKEN = os.environ.get("SLOTBOT_TOKEN", config.get("token", ""))
PREFIX = config.get("prefix", ",")
STAFF_ROLE_ID = int(config.get("staffrole", 0))
PREMIUM_ROLE_ID = int(config.get("premiumeroleid", 0))
GUILD_ID = int(config.get("guildid", 0))
CATEGORY_ID_1 = int(config.get("categoryid_1", 0))
CATEGORY_ID_2 = int(config.get("categoryid_2", 0))
SLOT_ROLE_ID = int(config.get("slot_role_id", 0))
LOG_CHANNEL_ID = int(config.get("log_channel_id", 0))
DEFAULT_PING_COUNT = int(config.get("default_ping_count", 3))
PING_RESET_HOURS = max(1, int(config.get("ping_reset_hours", 24)))
REMINDER_HOURS = max(0, int(config.get("reminder_hours", 24)))
TICKET_CATEGORY_ID = int(config.get("ticket_category_id", 0))

# ─── Bot Setup ───────────────────────────────────────────────────────────────
intents = discord.Intents.default()
intents.members = True
intents.message_content = True
bot = commands.Bot(
    command_prefix=PREFIX,
    intents=intents,
    allowed_mentions=discord.AllowedMentions.none(),
    status=discord.Status.dnd,
    activity=discord.Activity(type=discord.ActivityType.watching, name="Slot Management"),
)
bot.remove_command("help")
bot_start_time = time.time()

BANNER = f"""{Fore.CYAN}
    ███████╗██╗      ██████╗ ████████╗██████╗  ██████╗ ████████╗
    ██╔════╝██║     ██╔═══██╗╚══██╔══╝██╔══██╗██╔═══██╗╚══██╔══╝
    ███████╗██║     ██║   ██║   ██║   ██████╔╝██║   ██║   ██║
    ╚════██║██║     ██║   ██║   ██║   ██╔══██╗██║   ██║   ██║
    ███████║███████╗╚██████╔╝   ██║   ██████╔╝╚██████╔╝   ██║
    ╚══════╝╚══════╝ ╚═════╝    ╚═╝   ╚═════╝  ╚═════╝    ╚═╝
{Style.RESET_ALL}    Made By @rizamohamedt  •  github.com/rizamohamedt/SlotBot
"""


# ─── Helpers ─────────────────────────────────────────────────────────────────
def get_slot_owner(channel_id):
    for e in load_json(PINGCOUNT_PATH):
        if e.get("channelid") == channel_id:
            return e.get("userid")
    return None


def get_slot_data(channel_id):
    for e in load_json(PINGCOUNT_PATH):
        if e.get("channelid") == channel_id:
            return e
    return None


def get_user_slot(user_id):
    for e in load_json(PINGCOUNT_PATH):
        if e.get("userid") == user_id:
            return e
    return None


def remove_slot_data(channel_id, path=PINGCOUNT_PATH):
    data = [e for e in load_json(path) if e.get("channelid") != channel_id]
    save_json(path, data)


def is_blacklisted(user_id):
    return any(e.get("userid") == user_id for e in load_json(BLACKLIST_PATH))


def add_to_history(action, **kwargs):
    history = load_json(HISTORY_PATH)
    history.append({"action": action, "timestamp": int(datetime.datetime.now().timestamp()), **kwargs})
    if len(history) > 500:
        history = history[-500:]
    save_json(HISTORY_PATH, history)


def format_uptime(seconds):
    d, h, m, s = (
        int(seconds // 86400),
        int((seconds % 86400) // 3600),
        int((seconds % 3600) // 60),
        int(seconds % 60),
    )
    parts = []
    if d:
        parts.append(f"{d}d")
    if h:
        parts.append(f"{h}h")
    if m:
        parts.append(f"{m}m")
    parts.append(f"{s}s")
    return " ".join(parts)


def make_bar(cur, mx, length=10):
    if mx == 0:
        return "░" * length
    filled = int((cur / mx) * length)
    return "█" * filled + "░" * (length - filled)


async def send_log(guild, embed):
    if LOG_CHANNEL_ID:
        ch = guild.get_channel(LOG_CHANNEL_ID)
        if ch:
            try:
                await ch.send(embed=embed)
            except discord.HTTPException:
                logger.warning("Could not send audit log")


def build_rules_embed(guild):
    embed = discord.Embed(title="📜 Slot Rules", color=0x8A2BE2)
    rules = config.get("slot_rules") or (
        f"Use `{PREFIX}ping here` or `{PREFIX}ping everyone` in this channel. "
        f"Your allowance resets every {PING_RESET_HOURS}h.\n"
        "Check your balance and expiry with `/myslot`. Contact staff to renew."
    )
    rules = rules[:1024]
    embed.add_field(name="Rules", value=rules, inline=False)
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    return embed


# ─── Events ──────────────────────────────────────────────────────────────────
def blocked(channel, name):
    rules = load_json("channel_rules.json", {})
    return any(name in rules.get(str(key), []) for key in (channel.id, getattr(channel, "parent_id", None)))


class ChannelDisabled(commands.CheckFailure):
    pass


@bot.check
async def configured_server(ctx):
    if not ctx.guild:
        return False
    if not GUILD_ID:
        return ctx.command.name in ("setup", "help") and len(bot.guilds) == 1
    if ctx.guild.id != GUILD_ID:
        return False
    if blocked(ctx.channel, ctx.command.name):
        raise ChannelDisabled()
    return True


async def configured_interaction(interaction):
    name = (interaction.data or {}).get("name")
    if not GUILD_ID and name == "setup" and interaction.guild_id and len(bot.guilds) == 1:
        return True
    if GUILD_ID and interaction.guild_id == GUILD_ID:
        if name and blocked(interaction.channel, name):
            if interaction.type != discord.InteractionType.autocomplete:
                await interaction.response.send_message(
                    "This command is disabled in this channel.", ephemeral=True
                )
            return False
        return True
    if interaction.type != discord.InteractionType.autocomplete:
        await interaction.response.send_message(
            "Use the configured server. For first setup, invite me to one server and run /setup.",
            ephemeral=True,
        )
    return False


bot.tree.interaction_check = configured_interaction


@bot.event
async def on_ready():
    print(BANNER)
    logger.info(f"Logged in as {bot.user} (ID: {bot.user.id})")
    logger.info(f"Connected to {len(bot.guilds)} guild(s) | Prefix: {PREFIX}")
    for p in [DATA_PATH, PINGCOUNT_PATH, BLACKLIST_PATH, HISTORY_PATH, TICKETS_PATH, REDEEMS_PATH]:
        if not os.path.exists(p):
            save_json(p, [])
    if not expire_slots.is_running():
        expire_slots.start()
    if not expire_trials.is_running():
        expire_trials.start()
    if not reset_pings.is_running():
        reset_pings.start()
    try:
        synced = await bot.tree.sync()
        logger.info(f"Synced {len(synced)} slash command(s)")
    except Exception as e:
        logger.error(f"Failed to sync slash commands: {e}")


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, ChannelDisabled):
        return
    if isinstance(error, commands.MissingRole):
        await ctx.send(
            embed=discord.Embed(
                title="❌ Permission Denied",
                description="You lack the required role.",
                color=discord.Color.red(),
            ),
            delete_after=10,
        )
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(
            embed=discord.Embed(
                title="❌ Missing Argument",
                description=f"Missing: `{error.param.name}`. Use `{PREFIX}help`.",
                color=discord.Color.red(),
            ),
            delete_after=10,
        )
    elif isinstance(error, commands.BadArgument):
        await ctx.send(
            embed=discord.Embed(
                title="❌ Invalid Argument",
                description=f"Bad argument. Use `{PREFIX}help`.",
                color=discord.Color.red(),
            ),
            delete_after=10,
        )
    elif isinstance(error, commands.CommandOnCooldown):
        await ctx.send(
            embed=discord.Embed(
                title="⏳ Cooldown",
                description=f"Try again in **{error.retry_after:.1f}s**.",
                color=discord.Color.orange(),
            ),
            delete_after=5,
        )
    elif isinstance(error, commands.CheckFailure):
        await ctx.send(
            "Check your permissions and the configured server. An administrator can run the setup wizard."
        )
    elif isinstance(error, commands.CommandNotFound):
        pass
    else:
        logger.error(f"Error in {ctx.command}: {error}", exc_info=error)
        await ctx.send(
            embed=discord.Embed(
                title="⚠️ Error", description="An unexpected error occurred.", color=discord.Color.red()
            ),
            delete_after=10,
        )


# ─── Background Tasks ────────────────────────────────────────────────────────
@tasks.loop(minutes=1)
async def expire_slots():
    guild = bot.get_guild(GUILD_ID)
    if not guild or guild.unavailable:
        return
    now = time.time()
    for entry in load_json(PINGCOUNT_PATH):
        if (
            entry.get("managed_mentions")
            and entry["endtime"] > now
            and (entry["endtime"] > now + REMINDER_HOURS * 3600 or entry.get("reminded") == entry["endtime"])
        ):
            continue
        try:
            await maintain_slot(guild, entry["channelid"])
        except discord.HTTPException:
            logger.exception("Retrying slot %s next minute", entry["channelid"])


@serialized
async def maintain_slot(guild, channel_id):
    slot = get_slot_data(channel_id)
    if not slot:
        return
    remaining = slot["endtime"] - time.time()
    member = guild.get_member(slot["userid"])
    channel = guild.get_channel(channel_id)
    if remaining > 0:
        # Older releases explicitly granted the owner mass mentions.
        if channel and member and not slot.get("managed_mentions"):
            owner = channel.overwrites_for(member)
            bot_access = channel.overwrites_for(guild.me)
            bot_access.send_messages = bot_access.mention_everyone = True
            await channel.set_permissions(guild.me, overwrite=bot_access)
            owner.mention_everyone = False
            await channel.set_permissions(member, overwrite=owner)
            update_slot(
                channel_id, managed_mentions=True, held=slot.get("held", owner.send_messages is False)
            )
        if not member or remaining > REMINDER_HOURS * 3600 or slot.get("reminded") == slot["endtime"]:
            return
        try:
            await member.send(
                f"Your slot <#{channel_id}> in {guild.name} expires <t:{int(slot['endtime'])}:R>. Contact staff to renew."
            )
        except discord.Forbidden:
            logger.info("Member declined slot reminders")
        update_slot(channel_id, reminded=slot["endtime"])
        return

    if channel:
        await channel.set_permissions(guild.default_role, send_messages=False)
        if member:
            await channel.set_permissions(member, send_messages=False, mention_everyone=False)
    if member:
        for role_id in (PREMIUM_ROLE_ID, SLOT_ROLE_ID):
            role = guild.get_role(role_id)
            if role and role in member.roles:
                await member.remove_roles(role)
    archive = load_json("expired.json", {})
    archive[str(channel_id)] = slot
    save_json("expired.json", archive)
    for path in (PINGCOUNT_PATH, DATA_PATH):
        remove_slot_data(channel_id, path)
    add_to_history("expired", userid=slot["userid"], channelid=channel_id)
    notice = discord.Embed(
        title="Slot expired",
        description=f"<#{channel_id}> expired. Contact staff to renew.",
        color=discord.Color.red(),
    )
    await send_log(guild, notice)
    if channel:
        await channel.send(embed=notice)


def update_slot(channel_id, **changes):
    slots = load_json(PINGCOUNT_PATH)
    for slot in slots:
        if slot["channelid"] == channel_id:
            slot.update(changes)
            save_json(PINGCOUNT_PATH, slots)
            return


@expire_slots.before_loop
async def before_expire():
    await bot.wait_until_ready()


@tasks.loop(minutes=1)
@serialized
async def reset_pings():
    reset_deadline(int(time.time()), PING_RESET_HOURS, DEFAULT_PING_COUNT)


@reset_pings.before_loop
async def before_reset_pings():
    await bot.wait_until_ready()


# ─── Help ────────────────────────────────────────────────────────────────────
@bot.command()
async def help(ctx):
    embed = discord.Embed(title="SlotBot", color=0x5865F2)
    embed.add_field(
        name="Members",
        value=(
            f"`/redeem` claim a code privately · `/myslot` check balance and expiry\n"
            f"`{PREFIX}ping here` or `{PREFIX}ping everyone` inside your slot · `/ping` check latency"
        ),
        inline=False,
    )
    if int(config.get("trial_role_id", 0)):
        embed.add_field(name="Trial", value="`/trial` request one-time access", inline=False)
    embed.add_field(
        name="Staff",
        value=(
            f"`{PREFIX}create @alex 7 d 3 category1 shop` · `/limits` set ping budgets\n"
            f"`/expiring` review renewals · `{PREFIX}extend @alex 7 d` add a week\n"
            f"`{PREFIX}ticket` publish support panel · `{PREFIX}createredeem 7 d 3 category1 1` issue a code"
        ),
        inline=False,
    )
    embed.add_field(
        name="Administrators",
        value="`/setup` configure · `/setupcheck` diagnose · `/channelrule` restrict commands",
        inline=False,
    )
    embed.url = "https://github.com/rizamohamedt/SlotBot/blob/main/docs/commands.md"
    try:
        await ctx.send(embed=embed, delete_after=120)
    except discord.HTTPException:
        await ctx.send("\n".join(f"{f.name} — {f.value}" for f in embed.fields), delete_after=120)


@bot.tree.command(
    name="channelrule", description="Allow or block a SlotBot command in a channel and its threads"
)
@app_commands.default_permissions(administrator=True)
async def channelrule(
    interaction: discord.Interaction,
    channel: discord.TextChannel,
    action: Literal["block", "allow", "list"],
    command: str = "",
):
    if not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message("Administrators only.", ephemeral=True)
    rules = load_json("channel_rules.json", {})
    key = str(channel.id)
    names = set(rules.get(key, []))
    if action != "list":
        name = command.strip().lower().removeprefix(PREFIX).removeprefix("/")
        if name in ("channelrule", "setup", "setupcheck") or not (
            bot.get_command(name) or bot.tree.get_command(name)
        ):
            return await interaction.response.send_message(
                "Choose a SlotBot command other than setup, setupcheck or channelrule.", ephemeral=True
            )
        if action == "block":
            names.add(name)
        else:
            names.discard(name)
        rules[key] = sorted(names)
        save_json("channel_rules.json", rules)
        add_to_history(
            "channel_rule", staff=interaction.user.id, channelid=channel.id, command=name, change=action
        )
    await interaction.response.send_message(
        f"Blocked in {channel.mention}: " + (", ".join(sorted(names)) or "none"), ephemeral=True
    )


@bot.tree.command(name="setup", description="Configure SlotBot by choosing roles and categories")
@app_commands.default_permissions(administrator=True)
@serialized
async def slash_setup(
    interaction: discord.Interaction,
    staff: discord.Role,
    buyer: discord.Role,
    holder: discord.Role,
    first: discord.CategoryChannel,
    second: discord.CategoryChannel,
    pings: app_commands.Range[int, 0, 1000] = 3,
    logs: discord.TextChannel = None,
):
    if not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message("Administrators only.", ephemeral=True)
    values = dict(
        guildid=interaction.guild_id,
        staffrole=staff.id,
        premiumeroleid=buyer.id,
        slot_role_id=holder.id,
        categoryid_1=first.id,
        categoryid_2=second.id,
        default_ping_count=pings,
        log_channel_id=logs.id if logs else 0,
    )
    result = store_setup(interaction.guild, values)
    await interaction.response.send_message(result, ephemeral=True)


def store_setup(guild, values):
    current = load_json(CONFIG_PATH, {})
    if int(current.get("guildid", 0)) not in (0, guild.id):
        return "This installation already belongs to a different server."
    roles = [guild.get_role(values[k]) for k in ("staffrole", "premiumeroleid", "slot_role_id")]
    if any(not role or role.is_default() for role in roles) or roles[0] in roles[1:]:
        return "Choose valid roles and keep staff separate from buyers and holders."
    if any(
        not r.is_assignable() or r.permissions.administrator or r.permissions.manage_roles for r in roles[1:]
    ):
        return "Choose non-moderator buyer and holder roles below the bot, without Administrator or Manage Roles."
    cats = {values["categoryid_1"], values["categoryid_2"]}
    if len(cats) != 2 or not cats.issubset({c.id for c in guild.categories}):
        return "Choose two different categories in this server."
    if values["log_channel_id"] and not isinstance(
        guild.get_channel(values["log_channel_id"]), discord.TextChannel
    ):
        return "Choose a text channel for logs or skip it."
    current.update(values)
    save_json(CONFIG_PATH, current)
    return "Settings saved. Restart the bot, then run /setupcheck."


class SlotControls(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="My slot", style=discord.ButtonStyle.primary, custom_id="slot:status")
    async def status(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not GUILD_ID or interaction.guild_id != GUILD_ID:
            return await interaction.response.send_message("Server not configured.", ephemeral=True)
        await interaction.response.send_message(embed=slot_dashboard(interaction.user.id), ephemeral=True)


async def provision_slot(guild, member, duration, unit, pings, category, name, created_by):
    if duration < 1 or pings < 0 or unit not in ("d", "m"):
        raise ValueError("Invalid duration or ping allowance.")
    if member.bot:
        raise ValueError("Choose a server member.")
    category_id = CATEGORY_ID_1 if category == "category1" else CATEGORY_ID_2
    parent = discord.utils.get(guild.categories, id=category_id)
    roles = [guild.get_role(rid) for rid in {PREMIUM_ROLE_ID, SLOT_ROLE_ID}]
    if STAFF_ROLE_ID in (PREMIUM_ROLE_ID, SLOT_ROLE_ID, guild.id):
        raise ValueError("Staff must use a separate role.")
    if not parent or not all(roles):
        raise ValueError("Ask staff to check the configured category and slot roles.")
    now = int(time.time())
    end = now + duration * (86400 if unit == "d" else 30 * 86400)
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(
            view_channel=True, send_messages=False, mention_everyone=False
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True, send_messages=True, mention_everyone=True, embed_links=True
        ),
        member: discord.PermissionOverwrite(view_channel=True, send_messages=True, mention_everyone=False),
    }
    channel = await guild.create_text_channel(name, category=parent, overwrites=overwrites)
    granted = []
    try:
        for role in roles:
            if role not in member.roles:
                await member.add_roles(role)
                granted.append(role)
        card = build_rules_embed(guild)
        card.title = "Slot active"
        card.description = f"{member.mention} · {channel.mention}"
        card.add_field(name="Expires", value=f"<t:{end}:R>")
        card.add_field(name="Pings", value=f"{pings} per {PING_RESET_HOURS}h")
        await channel.send(embed=card, view=SlotControls())
        entry = dict(
            endtime=end,
            userid=member.id,
            channelid=channel.id,
            ping_count=pings,
            managed_mentions=True,
            max_pings=pings,
            created_at=now,
            created_by=created_by,
            warnings=0,
        )
        slots = load_json(PINGCOUNT_PATH)
        slots.append(entry)
        save_json(DATA_PATH, slots)
        save_json(PINGCOUNT_PATH, slots)
    except Exception:
        for role in granted:
            try:
                await member.remove_roles(role)
            except discord.HTTPException:
                logger.exception("Could not undo grant for %s", member.id)
        try:
            await channel.delete(reason="Slot setup failed")
        except discord.HTTPException:
            logger.exception("Incomplete slot in %s", channel.id)
        raise
    return channel


# ─── Staff: Create ───────────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def create(
    ctx,
    member: discord.Member = None,
    yoyo: int = None,
    cx: str = None,
    ping_count: int = None,
    category: str = "category1",
    *,
    name: str = None,
):
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}create @user 1 d 3 category1 Name`")
    if is_blacklisted(member.id):
        return await ctx.reply(f"❌ {member.mention} is **blacklisted**.")
    if not yoyo or yoyo < 1 or not cx:
        return await ctx.reply(f"❌ Usage: `{PREFIX}create @user 1 d 3 category1 Name`")
    if cx.lower() not in ("d", "m"):
        return await ctx.reply("❌ Use `d` (days) or `m` (months).")
    if ping_count is not None and ping_count < 0:
        return await ctx.reply("Ping allowance cannot be negative.")
    if ping_count is None:
        ping_count = DEFAULT_PING_COUNT
    if category.lower() not in ("category1", "category2"):
        return await ctx.reply("❌ Use `category1` or `category2`.")
    existing = get_user_slot(member.id)
    if existing:
        return await ctx.reply(f"⚠️ {member.mention} already has a slot in <#{existing['channelid']}>.")
    try:
        ch = await provision_slot(
            ctx.guild,
            member,
            yoyo,
            cx.lower(),
            ping_count,
            category.lower(),
            name or member.display_name,
            ctx.author.id,
        )
    except ValueError as exc:
        return await ctx.reply(str(exc))
    dur = f"{yoyo}{cx.lower()}"
    await ctx.reply(f"✅ Created slot {ch.mention} for {member.mention}")
    add_to_history("created", userid=member.id, channelid=ch.id, staff=ctx.author.id, duration=dur)
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Slot Created",
            description=f"**User:** {member.mention}\n**Channel:** {ch.mention}\n**Duration:** {dur}\n**By:** {ctx.author.mention}",
            color=discord.Color.green(),
            timestamp=datetime.datetime.now(),
        ),
    )


# ─── Staff: Renew ────────────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def renew(
    ctx, member: discord.Member = None, channel: discord.TextChannel = None, yoyo: int = None, cx: str = None
):
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}renew @user #channel 1 d`")
    if not channel:
        return await ctx.reply(f"❌ Usage: `{PREFIX}renew @user #channel 1 d`")
    if not yoyo or yoyo < 1 or not cx:
        return await ctx.reply(f"❌ Usage: `{PREFIX}renew @user #channel 1 d`")
    if cx.lower() not in ("d", "m"):
        return await ctx.reply("❌ Use `d` or `m`.")
    end_ts = int(
        (yoyo * 86400 if cx.lower() == "d" else yoyo * 30 * 86400) + datetime.datetime.now().timestamp()
    )
    archive = load_json("expired.json", {})
    previous = get_slot_data(channel.id) or archive.get(str(channel.id))
    active = get_user_slot(member.id)
    if not previous or previous["userid"] != member.id or is_blacklisted(member.id):
        return await ctx.reply("Choose a slot belonging to an eligible member.")
    if active and active["channelid"] != channel.id:
        return await ctx.reply("This member already has another slot.")
    if previous.get("held") and active:
        return await ctx.reply("Release the hold before renewal.")
    await channel.set_permissions(member, view_channel=True, send_messages=True, mention_everyone=False)
    for rid in [PREMIUM_ROLE_ID, SLOT_ROLE_ID]:
        r = ctx.guild.get_role(rid)
        if r:
            await member.add_roles(r)
    await channel.send(embed=build_rules_embed(ctx.guild))
    dur = (
        f"{yoyo} day{'s' if yoyo != 1 else ''}"
        if cx.lower() == "d"
        else f"{yoyo} month{'s' if yoyo != 1 else ''}"
    )
    ie = discord.Embed(
        title="🔄 Slot Renewed",
        description=f"**Owner:** {member.mention}\n**Duration:** {dur}\n**Expires:** <t:{end_ts}:R>",
        color=0x8A2BE2,
    )
    ie.set_footer(text=ctx.guild.name)
    if member.avatar:
        ie.set_author(name=str(member), icon_url=member.avatar.url)
    else:
        ie.set_author(name=str(member))
    await channel.send(embed=ie, view=SlotControls())
    renewed = dict(
        previous,
        endtime=end_ts,
        ping_count=previous.get("max_pings", DEFAULT_PING_COUNT),
        warnings=0,
        reminded=None,
        held=False,
    )
    if "budgets" in renewed:
        renewed["remaining"] = renewed["budgets"].copy()
    slots = [s for s in load_json(PINGCOUNT_PATH) if s["channelid"] != channel.id]
    slots.append(renewed)
    for path in (DATA_PATH, PINGCOUNT_PATH):
        save_json(path, slots)
    if archive.pop(str(channel.id), None):
        save_json("expired.json", archive)
    await ctx.reply(f"✅ Renewed {channel.mention} for {member.mention}")
    add_to_history("renewed", userid=member.id, channelid=channel.id, staff=ctx.author.id, duration=dur)
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Slot Renewed",
            description=f"**User:** {member.mention}\n**Channel:** {channel.mention}\n**Duration:** {dur}\n**By:** {ctx.author.mention}",
            color=discord.Color.blue(),
            timestamp=datetime.datetime.now(),
        ),
    )


# ─── Staff: Extend ───────────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def extend(ctx, member: discord.Member = None, yoyo: int = None, cx: str = None):
    """Extend a slot's duration without resetting the channel."""
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}extend @user 7 d`")
    if not yoyo or yoyo < 1 or not cx:
        return await ctx.reply(f"❌ Usage: `{PREFIX}extend @user 7 d`")
    if cx.lower() not in ("d", "m"):
        return await ctx.reply("❌ Use `d` or `m`.")
    slot = get_user_slot(member.id)
    if not slot:
        return await ctx.reply(f"❌ {member.mention} doesn't have a slot.")
    extra = yoyo * 86400 if cx.lower() == "d" else yoyo * 30 * 86400
    new_end = int(float(slot["endtime"]) + extra)
    dur = (
        f"{yoyo} day{'s' if yoyo != 1 else ''}"
        if cx.lower() == "d"
        else f"{yoyo} month{'s' if yoyo != 1 else ''}"
    )
    for p in [PINGCOUNT_PATH, DATA_PATH]:
        d = load_json(p)
        for e in d:
            if e.get("channelid") == slot["channelid"]:
                e["endtime"] = new_end
                break
        save_json(p, d)
    ch = ctx.guild.get_channel(slot["channelid"])
    if ch:
        await ch.send(
            embed=discord.Embed(
                title="⏳ Slot Extended",
                description=f"Slot extended by **{dur}**.\n**New Expiry:** <t:{new_end}:R> (<t:{new_end}:F>)",
                color=discord.Color.green(),
            )
        )
    await ctx.reply(f"✅ Extended {member.mention}'s slot by **{dur}**. New expiry: <t:{new_end}:R>")
    add_to_history(
        "extended", userid=member.id, channelid=slot["channelid"], staff=ctx.author.id, duration=dur
    )
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Slot Extended",
            description=f"**User:** {member.mention}\n**Extended by:** {dur}\n**By:** {ctx.author.mention}",
            color=discord.Color.green(),
            timestamp=datetime.datetime.now(),
        ),
    )


# ─── Staff: Transfer ─────────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def transfer(ctx, from_member: discord.Member = None, to_member: discord.Member = None):
    """Transfer slot ownership from one user to another."""
    if not from_member or not to_member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}transfer @from @to`")
    if is_blacklisted(to_member.id):
        return await ctx.reply(f"❌ {to_member.mention} is blacklisted.")
    if get_user_slot(to_member.id):
        return await ctx.reply(f"❌ {to_member.mention} already has a slot.")
    slot = get_user_slot(from_member.id)
    if not slot:
        return await ctx.reply(f"❌ {from_member.mention} doesn't have a slot.")
    ch = ctx.guild.get_channel(slot["channelid"])
    if not ch:
        return await ctx.reply("❌ Slot channel not found.")
    if slot.get("held") or slot["endtime"] <= time.time():
        return await ctx.reply("Only active slots can be transferred.")
    # Update permissions
    await ch.set_permissions(from_member, overwrite=None)
    await ch.set_permissions(to_member, view_channel=True, send_messages=True, mention_everyone=False)
    # Transfer roles
    for rid in [PREMIUM_ROLE_ID, SLOT_ROLE_ID]:
        r = ctx.guild.get_role(rid)
        if r:
            if r in from_member.roles:
                await from_member.remove_roles(r)
            await to_member.add_roles(r)
    # Update data
    for p in [PINGCOUNT_PATH, DATA_PATH]:
        d = load_json(p)
        for e in d:
            if e.get("channelid") == slot["channelid"]:
                e["userid"] = to_member.id
                break
        save_json(p, d)
    await ch.send(
        embed=discord.Embed(
            title="🔀 Slot Transferred",
            description=f"Ownership transferred from {from_member.mention} to {to_member.mention}.",
            color=0x8A2BE2,
        )
    )
    await ctx.reply(f"✅ Transferred slot from {from_member.mention} to {to_member.mention}")
    add_to_history(
        "transferred",
        from_user=from_member.id,
        to_user=to_member.id,
        channelid=slot["channelid"],
        staff=ctx.author.id,
    )
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Slot Transferred",
            description=f"**From:** {from_member.mention}\n**To:** {to_member.mention}\n**By:** {ctx.author.mention}",
            color=discord.Color.purple(),
            timestamp=datetime.datetime.now(),
        ),
    )


# ─── Staff: Revoke ───────────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def revoke(ctx, member: discord.Member = None, channel: discord.TextChannel = None):
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}revoke @user #channel`")
    if not channel:
        return await ctx.reply(f"❌ Usage: `{PREFIX}revoke @user #channel`")
    if get_slot_owner(channel.id) != member.id:
        return await ctx.reply("❌ Slot not found in database.")
    await channel.set_permissions(member, send_messages=False, mention_everyone=False)
    for rid in [PREMIUM_ROLE_ID, SLOT_ROLE_ID]:
        r = ctx.guild.get_role(rid)
        if r and r in member.roles:
            await member.remove_roles(r)
    remove_slot_data(channel.id, PINGCOUNT_PATH)
    remove_slot_data(channel.id, DATA_PATH)
    await channel.send(
        embed=discord.Embed(
            title="🚫 Slot Revoked", description=f"Revoked from {member.mention}.", color=discord.Color.red()
        ).set_footer(text=f"By {ctx.author.display_name}")
    )
    await ctx.reply(f"✅ Revoked {channel.mention} from {member.mention}")
    add_to_history("revoked", userid=member.id, channelid=channel.id, staff=ctx.author.id)
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Slot Revoked",
            description=f"**User:** {member.mention}\n**Channel:** {channel.mention}\n**By:** {ctx.author.mention}",
            color=discord.Color.red(),
            timestamp=datetime.datetime.now(),
        ),
    )


# ─── Staff: Hold / Unhold ────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def hold(ctx):
    uid = get_slot_owner(ctx.channel.id)
    if not uid:
        return await ctx.reply("❌ No slot owner found for this channel.")
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
    mem = ctx.guild.get_member(uid)
    if mem:
        await ctx.channel.set_permissions(mem, send_messages=False)
    update_slot(ctx.channel.id, held=True)
    await ctx.channel.send(
        embed=discord.Embed(
            title="⚠️ Slot On Hold",
            description=f"Report opened against <@{uid}>.\n**Do not deal with them until reopened.**",
            color=discord.Color.yellow(),
        )
        .set_thumbnail(url="https://www.iconsdb.com/icons/preview/white/warning-xxl.png")
        .set_footer(text=f"Held by {ctx.author.display_name}")
    )
    add_to_history("held", userid=uid, channelid=ctx.channel.id, staff=ctx.author.id)
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Slot Held",
            description=f"**Channel:** {ctx.channel.mention}\n**User:** <@{uid}>\n**By:** {ctx.author.mention}",
            color=discord.Color.yellow(),
            timestamp=datetime.datetime.now(),
        ),
    )


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def unhold(ctx):
    uid = get_slot_owner(ctx.channel.id)
    if not uid:
        return await ctx.reply("❌ No slot owner found for this channel.")
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
    mem = ctx.guild.get_member(uid)
    if mem:
        await ctx.channel.set_permissions(mem, send_messages=True, mention_everyone=False)
    update_slot(ctx.channel.id, held=False)
    await ctx.channel.send(
        embed=discord.Embed(
            title="✅ Slot Unheld",
            description="Case resolved. Slot is now open.",
            color=discord.Color.green(),
        ).set_footer(text=f"Unheld by {ctx.author.display_name}")
    )
    add_to_history("unheld", userid=uid, channelid=ctx.channel.id, staff=ctx.author.id)
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Slot Unheld",
            description=f"**Channel:** {ctx.channel.mention}\n**By:** {ctx.author.mention}",
            color=discord.Color.green(),
            timestamp=datetime.datetime.now(),
        ),
    )


# ─── Staff: Add / Remove Role ────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def add(ctx, member: discord.Member = None):
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}add @user`")
    role = ctx.guild.get_role(SLOT_ROLE_ID)
    if not role:
        return await ctx.reply("❌ Slot role not found.")
    if role in member.roles:
        return await ctx.reply(f"ℹ️ {member.mention} already has **{role.name}**.")
    await member.add_roles(role)
    await ctx.send(
        embed=discord.Embed(
            title="✅ Role Added",
            description=f"Added **{role.name}** to {member.mention}",
            color=discord.Color.green(),
        )
    )


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def remove(ctx, member: discord.Member = None):
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}remove @user`")
    role = ctx.guild.get_role(SLOT_ROLE_ID)
    if not role:
        return await ctx.reply("❌ Slot role not found.")
    if role not in member.roles:
        return await ctx.reply(f"ℹ️ {member.mention} doesn't have **{role.name}**.")
    await member.remove_roles(role)
    await ctx.send(
        embed=discord.Embed(
            title="✅ Role Removed",
            description=f"Removed **{role.name}** from {member.mention}",
            color=discord.Color.green(),
        )
    )


# ─── Staff: Delete ───────────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def delete(ctx):
    slot = get_slot_data(ctx.channel.id)
    archive = load_json("expired.json", {})
    if not slot and str(ctx.channel.id) not in archive:
        return await ctx.reply("This channel is not a managed slot.")
    await ctx.channel.delete(reason=f"Slot deleted by {ctx.author}")
    archive.pop(str(ctx.channel.id), None)
    save_json("expired.json", archive)
    for path in (PINGCOUNT_PATH, DATA_PATH):
        remove_slot_data(ctx.channel.id, path)
    add_to_history("deleted", channelid=ctx.channel.id, staff=ctx.author.id)
    if slot:
        member = ctx.guild.get_member(slot["userid"])
        if member:
            for role_id in (PREMIUM_ROLE_ID, SLOT_ROLE_ID):
                role = ctx.guild.get_role(role_id)
                if role and role in member.roles:
                    await member.remove_roles(role)
    await send_log(
        ctx.guild,
        discord.Embed(title="Slot deleted", description=f"#{ctx.channel.name} by {ctx.author.mention}"),
    )


# ─── Staff: Warn ─────────────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def warn(ctx, member: discord.Member = None, *, reason: str = "No reason provided"):
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}warn @user [reason]`")
    slot = get_user_slot(member.id)
    warn_count = 0
    if slot:
        d = load_json(PINGCOUNT_PATH)
        for e in d:
            if e.get("userid") == member.id:
                e["warnings"] = e.get("warnings", 0) + 1
                warn_count = e["warnings"]
                break
        save_json(PINGCOUNT_PATH, d)
    else:
        warn_count = 1
    e = discord.Embed(
        title="⚠️ Warning Issued",
        description=f"**User:** {member.mention}\n**Reason:** {reason}\n**Total Warnings:** {warn_count}",
        color=discord.Color.orange(),
    )
    e.set_footer(text=f"Warned by {ctx.author.display_name}")
    await ctx.send(embed=e)
    # DM the user
    try:
        dm_embed = discord.Embed(
            title="⚠️ You've Been Warned",
            description=f"**Server:** {ctx.guild.name}\n**Reason:** {reason}\n**Total Warnings:** {warn_count}\n\n*3 warnings may result in slot revocation.*",
            color=discord.Color.orange(),
        )
        await member.send(embed=dm_embed)
    except discord.Forbidden:
        pass
    add_to_history("warned", userid=member.id, staff=ctx.author.id, reason=reason, count=warn_count)
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Warning Issued",
            description=f"**User:** {member.mention}\n**Reason:** {reason}\n**Count:** {warn_count}\n**By:** {ctx.author.mention}",
            color=discord.Color.orange(),
            timestamp=datetime.datetime.now(),
        ),
    )


# ─── Staff: Blacklist / Unblacklist ──────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def blacklist(ctx, member: discord.Member = None, *, reason: str = "No reason provided"):
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}blacklist @user [reason]`")
    if is_blacklisted(member.id):
        return await ctx.reply(f"ℹ️ {member.mention} is already blacklisted.")
    bl = load_json(BLACKLIST_PATH)
    bl.append(
        {
            "userid": member.id,
            "reason": reason,
            "by": ctx.author.id,
            "timestamp": int(datetime.datetime.now().timestamp()),
        }
    )
    save_json(BLACKLIST_PATH, bl)
    # Revoke their slot if they have one
    slot = get_user_slot(member.id)
    if slot:
        ch = ctx.guild.get_channel(slot["channelid"])
        if ch:
            await ch.set_permissions(member, send_messages=False, mention_everyone=False)
        for rid in [PREMIUM_ROLE_ID, SLOT_ROLE_ID]:
            r = ctx.guild.get_role(rid)
            if r and r in member.roles:
                await member.remove_roles(r)
        remove_slot_data(slot["channelid"], PINGCOUNT_PATH)
        remove_slot_data(slot["channelid"], DATA_PATH)
    await ctx.send(
        embed=discord.Embed(
            title="🚫 User Blacklisted",
            description=f"{member.mention} has been blacklisted.\n**Reason:** {reason}",
            color=discord.Color.dark_red(),
        )
    )
    add_to_history("blacklisted", userid=member.id, staff=ctx.author.id, reason=reason)
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 User Blacklisted",
            description=f"**User:** {member.mention}\n**Reason:** {reason}\n**By:** {ctx.author.mention}",
            color=discord.Color.dark_red(),
            timestamp=datetime.datetime.now(),
        ),
    )


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def unblacklist(ctx, member: discord.Member = None):
    if not member:
        return await ctx.reply(f"❌ Usage: `{PREFIX}unblacklist @user`")
    if not is_blacklisted(member.id):
        return await ctx.reply(f"ℹ️ {member.mention} is not blacklisted.")
    bl = [e for e in load_json(BLACKLIST_PATH) if e.get("userid") != member.id]
    save_json(BLACKLIST_PATH, bl)
    await ctx.send(
        embed=discord.Embed(
            title="✅ User Unblacklisted",
            description=f"{member.mention} has been removed from the blacklist.",
            color=discord.Color.green(),
        )
    )
    add_to_history("unblacklisted", userid=member.id, staff=ctx.author.id)


# ─── Staff: Slotinfo / Slots ─────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def slotinfo(ctx, channel: discord.TextChannel = None):
    if not channel:
        channel = ctx.channel
    slot = get_slot_data(channel.id)
    if not slot:
        return await ctx.reply("❌ No slot data found.")
    mem = ctx.guild.get_member(slot["userid"])
    mem_str = mem.mention if mem else f"<@{slot['userid']}> (left)"
    end_ts = int(slot.get("endtime", 0))
    created_ts = int(slot.get("created_at", 0))
    pings = slot.get("ping_count", 0)
    mx = slot.get("max_pings", DEFAULT_PING_COUNT)
    warns = slot.get("warnings", 0)
    now = datetime.datetime.now().timestamp()
    total_dur = end_ts - created_ts if created_ts else 1
    elapsed = now - created_ts if created_ts else 0
    progress = min(elapsed / total_dur, 1.0) if total_dur > 0 else 0
    e = discord.Embed(title=f"📊 Slot Info – #{channel.name}", color=0x8A2BE2)
    e.add_field(name="👤 Owner", value=mem_str, inline=True)
    e.add_field(name="📢 Pings", value=f"{pings}/{mx} {make_bar(pings, mx)}", inline=True)
    e.add_field(name="⚠️ Warnings", value=str(warns), inline=True)
    e.add_field(name="⏰ Expires", value=f"<t:{end_ts}:R>" if end_ts else "Unknown", inline=True)
    if created_ts:
        e.add_field(name="📅 Created", value=f"<t:{created_ts}:F>", inline=True)
    e.add_field(
        name="⏳ Progress",
        value=f"{make_bar(int(progress * 100), 100, 15)} {int(progress * 100)}%",
        inline=False,
    )
    e.set_footer(text=ctx.guild.name)
    await ctx.send(embed=e)


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def slots(ctx):
    data = load_json(PINGCOUNT_PATH)
    if not data:
        return await ctx.reply("ℹ️ No active slots.")
    now = datetime.datetime.now().timestamp()
    lines = []
    for i, e in enumerate(data, 1):
        mem = ctx.guild.get_member(e["userid"])
        ms = mem.mention if mem else f"<@{e['userid']}>"
        ch = ctx.guild.get_channel(e["channelid"])
        cs = ch.mention if ch else f"#{e['channelid']}"
        et = int(e.get("endtime", 0))
        st = "🟢" if now < et else "🔴"
        lines.append(f"`{i}.` {st} {cs} → {ms} | <t:{et}:R>")
    embed = discord.Embed(title=f"🎰 All Slots ({len(data)})", description="\n".join(lines), color=0x8A2BE2)
    embed.set_footer(text=ctx.guild.name)
    await ctx.send(embed=embed)


# ─── Staff: Announce ─────────────────────────────────────────────────────────
@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def announce(ctx, *, message: str = None):
    if not message:
        return await ctx.reply(f"❌ Usage: `{PREFIX}announce Your message here`")
    e = discord.Embed(
        title="📢 Announcement", description=message, color=0x8A2BE2, timestamp=datetime.datetime.now()
    )
    if ctx.guild.icon:
        e.set_thumbnail(url=ctx.guild.icon.url)
    e.set_footer(text=f"Announced by {ctx.author.display_name}")
    await ctx.message.delete()
    await ctx.send(embed=e)


# ─── Staff: Setup Wizard ─────────────────────────────────────────────────────
@bot.command()
@commands.has_permissions(administrator=True)
async def setup(ctx):
    """Interactive setup wizard for first-time configuration."""
    e = discord.Embed(
        title="🔧 SlotBot Setup Wizard",
        description="I'll help you configure SlotBot! Answer the following questions.\n\n**Type `cancel` at any time to abort.**",
        color=0x8A2BE2,
    )
    await ctx.send(embed=e)

    def check(m):
        return m.author == ctx.author and m.channel == ctx.channel

    questions = [
        ("What is the **Staff Role ID**? (Right-click the role → Copy ID)", "staffrole"),
        ("What is the **Premium/Buyer Role ID**?", "premiumeroleid"),
        ("What is the **Slot Role ID**? (Role given to slot holders)", "slot_role_id"),
        ("What is the **Category 1 ID**? (For slot channels)", "categoryid_1"),
        ("What is the **Category 2 ID**? (Second category for slots)", "categoryid_2"),
        ("What is the **Log Channel ID**? (For audit logs, 0 to skip)", "log_channel_id"),
        ("How many **default pings** per slot? (e.g., 3)", "default_ping_count"),
    ]

    new_config = {}
    new_config["guildid"] = ctx.guild.id

    for question, key in questions:
        await ctx.send(embed=discord.Embed(description=question, color=0x8A2BE2))
        try:
            msg = await bot.wait_for("message", check=check, timeout=60)
            if msg.content.lower() == "cancel":
                return await ctx.send("❌ Setup cancelled.")
            value = int(msg.content)
            if value < 0 or (not value and key not in ("default_ping_count", "log_channel_id")):
                return await ctx.send("Invalid value. Setup cancelled.")
            new_config[key] = value
        except asyncio.TimeoutError:
            return await ctx.send("❌ Setup timed out.")
        except ValueError:
            return await ctx.send("❌ Invalid number. Setup cancelled.")

    await ctx.send(
        store_setup(ctx.guild, {k: new_config[k] for k in ("guildid", *(key for _, key in questions))})
    )


@bot.tree.command(name="trial", description="Claim one limited preview of this server's trial role")
async def trial(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True, thinking=True)
    result = await claim_trial(interaction.guild, interaction.user)
    await interaction.followup.send(result, ephemeral=True)


@serialized
async def claim_trial(guild, member):
    role_id = int(config.get("trial_role_id", 0))
    hours = int(config.get("trial_hours", 72))
    if not role_id or not 1 <= hours <= 720:
        return "Trials are disabled on this server."
    role = guild.get_role(role_id)
    if (
        not role
        or role_id in (STAFF_ROLE_ID, PREMIUM_ROLE_ID, SLOT_ROLE_ID)
        or not role.is_assignable()
        or role.permissions.value & ~discord.Permissions(view_channel=True, read_message_history=True).value
    ):
        return "Ask an administrator to configure a separate read-only trial role."
    if member.bot or is_blacklisted(member.id) or get_user_slot(member.id) or role in member.roles:
        return "You are not eligible for a trial."
    records = load_json("trials.json", {})
    key = str(member.id)
    if key in records:
        return "You have already claimed your trial."
    deadline = int(time.time()) + hours * 3600
    records[key] = {"role": role_id, "end": deadline}
    save_json("trials.json", records)
    try:
        await member.add_roles(role, reason="SlotBot trial")
    except discord.HTTPException:
        del records[key]
        save_json("trials.json", records)
        return "Could not grant access. Ask staff to check the trial role."
    add_to_history("trial_started", userid=member.id)
    return f"Trial access ends <t:{deadline}:R>."


@tasks.loop(minutes=1)
@serialized
async def expire_trials():
    """Close expired trials only after resolving the member's role access."""
    guild = bot.get_guild(GUILD_ID)
    if not guild or guild.unavailable:
        return
    records = load_json("trials.json", {})
    for key, record in records.items():
        if record.get("closed") or record["end"] > time.time():
            continue
        member_id = int(key)
        member = guild.get_member(member_id)
        role = guild.get_role(record["role"])
        if role is not None and member is None:
            try:
                member = await guild.fetch_member(member_id)
            except discord.NotFound:
                # The member has left the server and no longer holds the role.
                pass
            except discord.HTTPException:
                logger.warning("Retrying trial lookup for member %s", key)
                continue
        if member and role and role in member.roles:
            try:
                await member.remove_roles(role, reason="Trial ended")
            except discord.HTTPException:
                logger.warning("Retrying trial removal for member %s", key)
                continue
        record["closed"] = True
        save_json("trials.json", records)
        add_to_history("trial_ended", userid=member_id)


@bot.tree.command(name="limits", description="Staff: set a fresh split ping allowance for a slot")
@serialized
async def limits(
    interaction: discord.Interaction,
    channel: discord.TextChannel,
    here: app_commands.Range[int, 0, 1000],
    everyone: app_commands.Range[int, 0, 1000],
):
    if not any(r.id == STAFF_ROLE_ID for r in interaction.user.roles):
        return await interaction.response.send_message("Staff only.", ephemeral=True)
    slot = get_slot_data(channel.id)
    if not slot or slot["endtime"] <= time.time():
        return await interaction.response.send_message("Choose an active slot.", ephemeral=True)
    amounts = {"here": here, "everyone": everyone}
    update_slot(
        channel.id, budgets=amounts, remaining=amounts, max_pings=here + everyone, ping_count=here + everyone
    )
    add_to_history(
        "limits", staff=interaction.user.id, channelid=channel.id, userid=slot["userid"], **amounts
    )
    await interaction.response.send_message(
        f"{channel.mention} refilled with {here} here and {everyone} everyone pings.", ephemeral=True
    )


# ─── User: Ping ──────────────────────────────────────────────────────────────
@bot.command()
@serialized
async def ping(ctx, mention: str = "here"):
    target = mention.lower().removeprefix("@")
    if target not in {"here", "everyone"}:
        return await ctx.send(f"Use `{PREFIX}ping here` or `{PREFIX}ping everyone`.")
    now = int(time.time())
    deadline = reset_deadline(now, PING_RESET_HOURS, DEFAULT_PING_COUNT)
    slot = get_slot_data(ctx.channel.id)
    if not slot or slot["userid"] != ctx.author.id:
        own = get_user_slot(ctx.author.id)
        if own:
            return await ctx.send(f"Use this in your slot: <#{own['channelid']}>.")
        return await ctx.send("No active slot for this account. Use /myslot or ask staff to check the owner.")
    if slot.get("held") or slot["endtime"] <= now or is_blacklisted(ctx.author.id):
        return await ctx.send("This slot is not active.")
    if slot["ping_count"] <= 0:
        return await ctx.send(f"No pings left. Your allowance resets <t:{deadline}:R>.")
    remaining = slot.get("remaining")
    if remaining is not None and remaining[target] <= 0:
        return await ctx.send(f"No {target} pings left. Resets <t:{deadline}:R>.")
    cooldown = slot.get("last_ping", 0) + 30
    if cooldown > now:
        return await ctx.send(f"Try again <t:{cooldown}:R>.")
    if not ctx.channel.permissions_for(ctx.guild.me).mention_everyone:
        return await ctx.send("The bot needs Mention Everyone in this channel.")
    await ctx.send(
        f"@{target}",
        allowed_mentions=discord.AllowedMentions(everyone=True, users=False, roles=False),
        delete_after=5,
    )
    left = slot["ping_count"] - 1
    changes = dict(ping_count=left, last_ping=now)
    if remaining is not None:
        remaining[target] -= 1
        changes["remaining"] = remaining
    update_slot(ctx.channel.id, **changes)
    add_to_history("ping", userid=ctx.author.id, channelid=ctx.channel.id, target=target)
    await ctx.send(f"{left}/{slot.get('max_pings', DEFAULT_PING_COUNT)} pings left · resets <t:{deadline}:R>")


# ─── User: Nuke ──────────────────────────────────────────────────────────────
@bot.command()
async def nuke(ctx):
    slot = get_slot_data(ctx.channel.id)
    if not slot:
        return await ctx.send("❌ Not a slot channel.")
    is_owner = slot["userid"] == ctx.author.id
    staff_role = ctx.guild.get_role(STAFF_ROLE_ID)
    is_staff = staff_role and staff_role in ctx.author.roles
    if not is_owner and not is_staff:
        return await ctx.send("❌ No permission.")
    deleted = await ctx.channel.purge(limit=None, check=lambda m: m.author != bot.user or not m.embeds)
    await ctx.send(
        embed=discord.Embed(
            title="💣 Nuked", description=f"Cleared **{len(deleted)}** messages.", color=discord.Color.red()
        ).set_footer(text=f"By {ctx.author.display_name}"),
        delete_after=10,
    )


# ─── User: My Slot ───────────────────────────────────────────────────────────
@bot.command()
async def myslot(ctx):
    await ctx.send(embed=slot_dashboard(ctx.author.id))


def slot_dashboard(user_id):
    now = int(time.time())
    deadline = reset_deadline(now, PING_RESET_HOURS, DEFAULT_PING_COUNT)
    slot = get_user_slot(user_id)
    if not slot:
        return discord.Embed(
            title="No active slot", description="Have a code? Use `/redeem` to claim it privately."
        )
    expired = slot["endtime"] <= now
    status = "Expired" if expired else "On hold" if slot.get("held") else "Active"
    embed = discord.Embed(
        title=f"Your slot · {status}", description=f"<#{slot['channelid']}>", color=0x5865F2
    )
    left, limit = slot["ping_count"], slot.get("max_pings", DEFAULT_PING_COUNT)
    embed.add_field(name="Pings", value=f"{left}/{limit}  {make_bar(left, limit)}", inline=False)
    if "remaining" in slot:
        for target, amount in slot["remaining"].items():
            embed.add_field(name=f"@{target}", value=f"{amount}/{slot['budgets'][target]}")
    embed.add_field(name="Resets", value=f"<t:{deadline}:R>")
    embed.add_field(name="Expires", value=f"<t:{int(slot['endtime'])}:R>")
    embed.add_field(name="Warnings", value=str(slot.get("warnings", 0)))
    embed.set_footer(text=f"Use {PREFIX}ping here or {PREFIX}ping everyone in your slot.")
    return embed


@bot.command()
async def stats(ctx):
    data = load_json(PINGCOUNT_PATH)
    history = load_json(HISTORY_PATH)
    bl = load_json(BLACKLIST_PATH)
    now = datetime.datetime.now().timestamp()
    total = len(data)
    active = sum(1 for e in data if now < float(e.get("endtime", 0)))
    expired = total - active
    total_warns = sum(e.get("warnings", 0) for e in data)
    uptime_secs = time.time() - bot_start_time
    # Count actions in last 24h
    day_ago = now - 86400
    recent = [h for h in history if h.get("timestamp", 0) > day_ago]
    created_24h = sum(1 for h in recent if h["action"] == "created")
    e = discord.Embed(title="📊 SlotBot Statistics", color=0x8A2BE2)
    e.add_field(name="🎰 Total Slots", value=f"**{total}**", inline=True)
    e.add_field(name="🟢 Active", value=f"**{active}** {make_bar(active, max(total, 1))}", inline=True)
    e.add_field(name="🔴 Expired", value=f"**{expired}**", inline=True)
    e.add_field(name="👥 Members", value=f"**{ctx.guild.member_count}**", inline=True)
    e.add_field(name="🏓 Latency", value=f"**{round(bot.latency * 1000)}ms**", inline=True)
    e.add_field(name="⏱️ Uptime", value=f"**{format_uptime(uptime_secs)}**", inline=True)
    e.add_field(name="⚠️ Total Warnings", value=f"**{total_warns}**", inline=True)
    e.add_field(name="🚫 Blacklisted", value=f"**{len(bl)}**", inline=True)
    e.add_field(name="📈 Created (24h)", value=f"**{created_24h}**", inline=True)
    e.add_field(name="📜 History Entries", value=f"**{len(history)}**", inline=True)
    if ctx.guild.icon:
        e.set_thumbnail(url=ctx.guild.icon.url)
    e.set_footer(text="SlotBot v3.0 • @rizamohamedt")
    await ctx.send(embed=e)


# ─── User: Uptime ────────────────────────────────────────────────────────────
@bot.command()
async def uptime(ctx):
    secs = time.time() - bot_start_time
    e = discord.Embed(
        title="⏱️ Bot Uptime",
        description=f"**{format_uptime(secs)}**\n\nStarted <t:{int(bot_start_time)}:R>",
        color=0x8A2BE2,
    )
    e.add_field(name="Latency", value=f"{round(bot.latency * 1000)}ms", inline=True)
    await ctx.send(embed=e)


# ─── User: Server Info ───────────────────────────────────────────────────────
@bot.command()
async def serverinfo(ctx):
    g = ctx.guild
    e = discord.Embed(title=f"🏠 {g.name}", color=0x8A2BE2)
    if g.icon:
        e.set_thumbnail(url=g.icon.url)
    e.add_field(name="👑 Owner", value=g.owner.mention if g.owner else "Unknown", inline=True)
    e.add_field(name="👥 Members", value=f"**{g.member_count}**", inline=True)
    e.add_field(
        name="💬 Channels",
        value=f"**{len(g.text_channels)}** text / **{len(g.voice_channels)}** voice",
        inline=True,
    )
    e.add_field(name="🎭 Roles", value=f"**{len(g.roles)}**", inline=True)
    e.add_field(name="😀 Emojis", value=f"**{len(g.emojis)}**", inline=True)
    e.add_field(name="🔒 Verification", value=str(g.verification_level).title(), inline=True)
    e.add_field(name="📅 Created", value=f"<t:{int(g.created_at.timestamp())}:F>", inline=True)
    e.add_field(name="🆔 Server ID", value=f"`{g.id}`", inline=True)
    slots_data = load_json(PINGCOUNT_PATH)
    e.add_field(name="🎰 Active Slots", value=f"**{len(slots_data)}**", inline=True)
    if g.banner:
        e.set_image(url=g.banner.url)
    e.set_footer(text=f"Requested by {ctx.author.display_name}")
    await ctx.send(embed=e)


# ─── User: Leaderboard ───────────────────────────────────────────────────────
@bot.command()
async def leaderboard(ctx):
    data = load_json(PINGCOUNT_PATH)
    if not data:
        return await ctx.send("ℹ️ No slots to show.")
    now = datetime.datetime.now().timestamp()
    # Sort by remaining time (most time left = top)
    active = [e for e in data if now < float(e.get("endtime", 0))]
    active.sort(key=lambda x: float(x.get("endtime", 0)), reverse=True)
    medals = ["🥇", "🥈", "🥉"]
    lines = []
    for i, e in enumerate(active[:10]):
        mem = ctx.guild.get_member(e["userid"])
        ms = mem.mention if mem else f"<@{e['userid']}>"
        et = int(e.get("endtime", 0))
        remaining = et - now
        days_left = int(remaining / 86400)
        medal = medals[i] if i < 3 else f"`{i + 1}.`"
        lines.append(f"{medal} {ms} — **{days_left}** days left (<t:{et}:R>)")
    embed = discord.Embed(
        title="🏆 Slot Leaderboard",
        description="\n".join(lines) if lines else "No active slots.",
        color=0xFFD700,
    )
    embed.set_footer(text=f"Top {len(lines)} slots by remaining time")
    await ctx.send(embed=embed)


# ─── User: History ────────────────────────────────────────────────────────────
@bot.command()
async def history(ctx):
    hist = load_json(HISTORY_PATH)
    if not hist:
        return await ctx.send("ℹ️ No history yet.")
    recent = hist[-15:][::-1]  # Last 15, newest first
    action_icons = {
        "created": "🎰",
        "renewed": "🔄",
        "revoked": "🚫",
        "expired": "⏰",
        "transferred": "🔀",
        "extended": "⏳",
        "held": "⚠️",
        "unheld": "✅",
        "warned": "⚠️",
        "blacklisted": "🚫",
        "unblacklisted": "✅",
        "deleted": "🗑️",
    }
    lines = []
    for h in recent:
        icon = action_icons.get(h["action"], "📋")
        ts = h.get("timestamp", 0)
        uid = h.get("userid", h.get("from_user", 0))
        lines.append(f"{icon} **{h['action'].title()}** — <@{uid}> <t:{ts}:R>")
    embed = discord.Embed(title="📜 Recent Activity", description="\n".join(lines), color=0x8A2BE2)
    embed.set_footer(text=f"Showing last {len(recent)} actions")
    await ctx.send(embed=embed)


# ─── Slash Commands ──────────────────────────────────────────────────────────
@bot.tree.command(name="ping", description="Check bot latency")
async def slash_ping(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=discord.Embed(
            title="🏓 Pong!", description=f"Latency: **{round(bot.latency * 1000)}ms**", color=0x8A2BE2
        ),
        ephemeral=True,
    )


@bot.tree.command(name="slotinfo", description="View slot information")
@app_commands.describe(channel="The slot channel to check")
async def slash_slotinfo(interaction: discord.Interaction, channel: discord.TextChannel = None):
    if not channel:
        channel = interaction.channel
    slot = get_slot_data(channel.id)
    if not slot:
        return await interaction.response.send_message("No slot data found.", ephemeral=True)
    mem = interaction.guild.get_member(slot["userid"])
    ms = mem.mention if mem else f"<@{slot['userid']}> (left)"
    et = int(slot.get("endtime", 0))
    pings = slot.get("ping_count", 0)
    mx = slot.get("max_pings", 3)
    e = discord.Embed(title="Slot Info", color=0x8A2BE2)
    e.add_field(name="Owner", value=ms, inline=True)
    e.add_field(name="Pings", value=f"{pings}/{mx}", inline=True)
    e.add_field(name="Expires", value=f"<t:{et}:R>" if et else "Unknown", inline=True)
    await interaction.response.send_message(embed=e)


@bot.tree.command(name="stats", description="View bot statistics")
async def slash_stats(interaction: discord.Interaction):
    data = load_json(PINGCOUNT_PATH)
    now = datetime.datetime.now().timestamp()
    total = len(data)
    active = sum(1 for e in data if now < float(e.get("endtime", 0)))
    e = discord.Embed(title="Bot Statistics", color=0x8A2BE2)
    e.add_field(name="Total Slots", value=str(total), inline=True)
    e.add_field(name="Active", value=str(active), inline=True)
    e.add_field(name="Latency", value=f"{round(bot.latency * 1000)}ms", inline=True)
    e.add_field(name="Members", value=str(interaction.guild.member_count), inline=True)
    e.add_field(name="Uptime", value=format_uptime(time.time() - bot_start_time), inline=True)
    if interaction.guild.icon:
        e.set_thumbnail(url=interaction.guild.icon.url)
    await interaction.response.send_message(embed=e)


@bot.tree.command(name="myslot", description="View your slot information")
async def slash_myslot(interaction: discord.Interaction):
    await interaction.response.send_message(embed=slot_dashboard(interaction.user.id), ephemeral=True)


@bot.tree.command(name="setupcheck", description="Check slot categories, role hierarchy and bot permissions")
@app_commands.default_permissions(administrator=True)
async def setupcheck(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message("Administrators only.", ephemeral=True)
    guild = interaction.guild
    issues = []
    for name, role_id in (("staff", STAFF_ROLE_ID), ("buyer", PREMIUM_ROLE_ID), ("slot", SLOT_ROLE_ID)):
        role = guild.get_role(role_id)
        if not role or role.is_default():
            issues.append(f"Configure a valid {name} role.")
        elif name != "staff" and not role.is_assignable():
            issues.append(f"Move the bot above the {name} role or choose an assignable role.")
    if STAFF_ROLE_ID in (PREMIUM_ROLE_ID, SLOT_ROLE_ID):
        issues.append("Choose a separate staff role.")
    for number, category_id in enumerate((CATEGORY_ID_1, CATEGORY_ID_2), 1):
        category = discord.utils.get(guild.categories, id=category_id)
        if not category:
            issues.append(f"Category {number} is missing.")
            continue
        perms = category.permissions_for(guild.me)
        required = (
            "view_channel",
            "manage_channels",
            "manage_roles",
            "send_messages",
            "embed_links",
            "mention_everyone",
            "manage_messages",
            "read_message_history",
        )
        missing = [name.replace("_", " ") for name in required if not getattr(perms, name)]
        if missing:
            issues.append(f"{category.name} needs " + ", ".join(missing))
    if LOG_CHANNEL_ID and not guild.get_channel(LOG_CHANNEL_ID):
        issues.append("Check the audit channel ID.")
    embed = discord.Embed(
        title="Setup check",
        description="\n".join(issues) or "Slot categories, roles and permissions look good.",
        color=discord.Color.orange() if issues else discord.Color.green(),
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="expiring", description="Staff: show the next 20 slots due for renewal")
async def expiring(interaction: discord.Interaction, days: app_commands.Range[int, 1, 90] = 7):
    if not any(role.id == STAFF_ROLE_ID for role in interaction.user.roles):
        return await interaction.response.send_message("Staff only.", ephemeral=True)
    now = time.time()
    due = sorted(
        (slot for slot in load_json(PINGCOUNT_PATH) if now < slot["endtime"] <= now + days * 86400),
        key=lambda s: s["endtime"],
    )
    rows = [f"<#{s['channelid']}> · <@{s['userid']}> · <t:{int(s['endtime'])}:R>" for s in due[:20]]
    embed = discord.Embed(
        title=f"Next {days} days · {len(due)} due",
        description="\n".join(rows) or "No renewals due.",
        color=0x5865F2,
    )
    embed.set_footer(text=f"Extend without resetting pings: {PREFIX}extend @member 7 d")
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="serverinfo", description="View server information")
async def slash_serverinfo(interaction: discord.Interaction):
    g = interaction.guild
    e = discord.Embed(title=g.name, color=0x8A2BE2)
    if g.icon:
        e.set_thumbnail(url=g.icon.url)
    e.add_field(name="Members", value=str(g.member_count), inline=True)
    e.add_field(name="Channels", value=f"{len(g.text_channels)}T / {len(g.voice_channels)}V", inline=True)
    e.add_field(name="Roles", value=str(len(g.roles)), inline=True)
    e.add_field(name="Created", value=f"<t:{int(g.created_at.timestamp())}:F>", inline=True)
    await interaction.response.send_message(embed=e)


@bot.tree.command(name="leaderboard", description="View slot leaderboard")
async def slash_leaderboard(interaction: discord.Interaction):
    data = load_json(PINGCOUNT_PATH)
    now = datetime.datetime.now().timestamp()
    active = sorted(
        [e for e in data if now < float(e.get("endtime", 0))],
        key=lambda x: float(x.get("endtime", 0)),
        reverse=True,
    )
    medals = ["1.", "2.", "3."]
    lines = []
    for i, e in enumerate(active[:10]):
        mem = interaction.guild.get_member(e["userid"])
        ms = mem.mention if mem else f"<@{e['userid']}> "
        et = int(e.get("endtime", 0))
        days = int((et - now) / 86400)
        m = medals[i] if i < 3 else f"{i + 1}."
        lines.append(f"{m} {ms} - {days} days left")
    embed = discord.Embed(
        title="Slot Leaderboard",
        description="\n".join(lines) if lines else "No active slots.",
        color=0xFFD700,
    )
    await interaction.response.send_message(embed=embed)


# ─── Ticket System ───────────────────────────────────────────────────────────
opening_tickets = set()
closing_tickets = set()


async def transcript_file(channel):
    output = io.BytesIO()
    async for message in channel.history(limit=None, oldest_first=True):
        stamp = message.created_at.isoformat()
        line = f"[{stamp}] {message.author.display_name} ({message.author.id}): {message.content}\n"
        output.write(line.encode("utf-8"))
        for item in message.attachments:
            output.write(f"  attachment: {item.filename}\n".encode("utf-8"))
        if output.tell() > 8 * 1024 * 1024:
            raise ValueError("Transcript exceeds 8 MiB.")
    output.seek(0)
    return discord.File(output, filename=f"ticket-{channel.id}.txt")


async def close_ticket_channel(channel, actor):
    guild = channel.guild
    ticket = next((t for t in load_json(TICKETS_PATH) if t["channelid"] == channel.id), None)
    if not ticket or guild.id != GUILD_ID:
        return await channel.send("This is not an open ticket.")
    if actor.id != ticket["userid"] and guild.get_role(STAFF_ROLE_ID) not in actor.roles:
        return await channel.send("Only staff or the person who opened this ticket can close it.")
    if channel.id in closing_tickets:
        return
    closing_tickets.add(channel.id)
    try:
        creator = guild.get_member(ticket["userid"])
        if creator:
            try:
                transcript = await transcript_file(channel)
            except ValueError:
                return await channel.send(
                    "Transcript exceeds 8 MiB. Ask staff to archive this ticket manually."
                )
            try:
                await creator.send(f"Ticket transcript · {guild.name} / #{channel.name}", file=transcript)
            except discord.Forbidden:
                if guild.get_role(STAFF_ROLE_ID) not in actor.roles:
                    return await channel.send(
                        "Enable direct messages for your transcript, then try closing again."
                    )
                transcript = await transcript_file(channel)
                await actor.send(f"Owner DMs disabled. Archive for #{channel.name}", file=transcript)
        await channel.delete(reason=f"Ticket closed by {actor}")
        save_json(TICKETS_PATH, [t for t in load_json(TICKETS_PATH) if t["channelid"] != channel.id])
        add_to_history("ticket_closed", userid=actor.id, channelid=channel.id)
        await send_log(
            guild, discord.Embed(title="Ticket closed", description=f"#{channel.name} · {actor.mention}")
        )
    except discord.HTTPException:
        logger.exception("Ticket close failed for %s", channel.id)
        await channel.send("Could not finish closing. Check transcript delivery and channel permissions.")
    finally:
        closing_tickets.discard(channel.id)


class TicketCloseButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Close ticket", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        await close_ticket_channel(interaction.channel, interaction.user)


class TicketCreateButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Create Ticket", style=discord.ButtonStyle.green, emoji="🎫", custom_id="create_ticket"
    )
    async def create_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not GUILD_ID or interaction.guild_id != GUILD_ID:
            return await interaction.response.send_message("Server not configured.", ephemeral=True)
        if interaction.user.id in opening_tickets:
            return await interaction.response.send_message("Already opening your ticket.", ephemeral=True)
        opening_tickets.add(interaction.user.id)
        try:
            await interaction.response.defer(ephemeral=True, thinking=True)
            await self.open_ticket(interaction)
        finally:
            opening_tickets.discard(interaction.user.id)

    async def open_ticket(self, interaction):
        # Check if user already has an open ticket
        tickets = load_json(TICKETS_PATH)
        existing = next((t for t in tickets if t.get("userid") == interaction.user.id), None)
        if existing:
            ch = interaction.guild.get_channel(existing["channelid"])
            if ch:
                return await interaction.followup.send(
                    f"❌ You already have an open ticket: {ch.mention}", ephemeral=True
                )
            else:
                tickets = [t for t in tickets if t.get("userid") != interaction.user.id]
                save_json(TICKETS_PATH, tickets)
        # Create ticket channel
        cat = (
            discord.utils.get(interaction.guild.categories, id=TICKET_CATEGORY_ID)
            if TICKET_CATEGORY_ID
            else None
        )
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, attach_files=True, embed_links=True
            ),
            interaction.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        }
        staff_role = interaction.guild.get_role(STAFF_ROLE_ID)
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        ch = await interaction.guild.create_text_channel(
            f"ticket-{interaction.user.name}", category=cat, overwrites=overwrites
        )
        # Save ticket
        tickets = load_json(TICKETS_PATH)
        tickets.append(
            {
                "userid": interaction.user.id,
                "channelid": ch.id,
                "created_at": int(datetime.datetime.now().timestamp()),
            }
        )
        save_json(TICKETS_PATH, tickets)
        # Send welcome embed
        e = discord.Embed(
            title="🎫 Ticket Opened",
            description=f"Welcome {interaction.user.mention}!\n\nPlease describe your issue or request.\nA staff member will assist you shortly.\n\n**Click the button below to close this ticket.**",
            color=0x8A2BE2,
        )
        e.set_footer(text=f"Ticket created by {interaction.user.display_name}")
        await ch.send(embed=e, view=TicketCloseButton())
        await ch.send(
            f"{interaction.user.mention} {staff_role.mention if staff_role else ''}",
            allowed_mentions=discord.AllowedMentions(
                users=[interaction.user], roles=[staff_role] if staff_role else False, everyone=False
            ),
        )
        await interaction.followup.send(f"✅ Ticket created: {ch.mention}", ephemeral=True)
        add_to_history("ticket_created", userid=interaction.user.id, channelid=ch.id)
        await send_log(
            interaction.guild,
            discord.Embed(
                title="📋 Ticket Created",
                description=f"**User:** {interaction.user.mention}\n**Channel:** {ch.mention}",
                color=discord.Color.green(),
                timestamp=datetime.datetime.now(),
            ),
        )


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def ticket(ctx):
    """Send a ticket panel with a create button."""
    e = discord.Embed(
        title="🎫 Support Tickets",
        description="Need help? Want to buy a slot? Have an issue?\n\n**Click the button below to create a ticket!**\n\nA private channel will be created for you.",
        color=0x8A2BE2,
    )
    if ctx.guild.icon:
        e.set_thumbnail(url=ctx.guild.icon.url)
    e.set_footer(text=f"{ctx.guild.name} • Ticket System")
    await ctx.message.delete()
    await ctx.send(embed=e, view=TicketCreateButton())
    logger.info(f"Ticket panel sent by {ctx.author}")


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def closeticket(ctx):
    await close_ticket_channel(ctx.channel, ctx.author)


# ─── Redeem System ───────────────────────────────────────────────────────────
def generate_redeem_code(length=12):
    """Generate a random redeem code."""
    chars = string.ascii_uppercase + string.digits
    code = "-".join("".join(secrets.choice(chars) for _ in range(4)) for _ in range(length // 4))
    return code


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def createredeem(
    ctx, duration: int = None, unit: str = None, pings: int = None, category: str = "category1", uses: int = 1
):
    """Create a redeem code for a slot. Usage: ,createredeem 7 d 3 category1 1"""
    if uses < 1 or (pings is not None and pings < 0):
        return await ctx.reply("Use a positive claim count and a nonnegative ping allowance.")
    if not duration or duration < 1 or not unit:
        return await ctx.reply(
            f"❌ Usage: `{PREFIX}createredeem 7 d 3 category1 1`\n`duration unit pings category uses`"
        )
    if unit.lower() not in ("d", "m"):
        return await ctx.reply("❌ Unit must be `d` (days) or `m` (months).")
    if pings is None:
        pings = DEFAULT_PING_COUNT
    if category.lower() not in ("category1", "category2"):
        return await ctx.reply("❌ Category must be `category1` or `category2`.")
    code = generate_redeem_code()
    redeems = load_json(REDEEMS_PATH)
    redeems.append(
        {
            "code": code,
            "duration": duration,
            "unit": unit.lower(),
            "pings": pings,
            "category": category.lower(),
            "max_uses": uses,
            "uses": 0,
            "created_by": ctx.author.id,
            "created_at": int(datetime.datetime.now().timestamp()),
            "redeemed_by": [],
        }
    )
    save_json(REDEEMS_PATH, redeems)
    dur_str = (
        f"{duration} day{'s' if duration != 1 else ''}"
        if unit.lower() == "d"
        else f"{duration} month{'s' if duration != 1 else ''}"
    )
    e = discord.Embed(title="🎟️ Redeem Code Created", color=discord.Color.green())
    e.add_field(name="Code", value=f"```{code}```", inline=False)
    e.add_field(name="Duration", value=dur_str, inline=True)
    e.add_field(name="Pings", value=str(pings), inline=True)
    e.add_field(name="Category", value=category, inline=True)
    e.add_field(name="Max Uses", value=str(uses), inline=True)
    e.set_footer(text=f"Created by {ctx.author.display_name}")
    try:
        await ctx.author.send(embed=e)
    except discord.HTTPException:
        save_json(REDEEMS_PATH, redeems[:-1])
        return await ctx.reply("Enable direct messages and try again. No code was issued.")
    await ctx.reply("Code sent privately.")
    add_to_history("redeem_created", staff=ctx.author.id, duration=dur_str)
    await send_log(
        ctx.guild,
        discord.Embed(
            title="📋 Redeem Code Created",
            description=f"**Duration:** {dur_str}\n**Uses:** {uses}\n**By:** {ctx.author.mention}",
            color=discord.Color.green(),
            timestamp=datetime.datetime.now(),
        ),
    )
    logger.info(f"Redeem code created by {ctx.author}")


@bot.command()
async def redeem(ctx, code: str = None):
    if code:
        try:
            await ctx.message.delete()
        except discord.HTTPException:
            pass
    await ctx.send("Use `/redeem` so your code stays private.", delete_after=15)


@bot.tree.command(name="redeem", description="Claim a slot privately with a code from staff")
@app_commands.checks.cooldown(3, 60)
async def slash_redeem(interaction: discord.Interaction, code: str):
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        result = await claim_slot(interaction.guild, interaction.user, code.strip())
    except discord.HTTPException:
        logger.exception("Discord rejected slot provisioning")
        result = "Discord could not finish setup. Ask staff to check channel and role permissions."
    await interaction.followup.send(result, ephemeral=True)


@slash_redeem.error
async def redeem_error(interaction, error):
    if isinstance(error, app_commands.CommandOnCooldown):
        return await interaction.response.send_message(
            f"Try again in {error.retry_after:.0f}s.", ephemeral=True
        )
    raise error


@serialized
async def claim_slot(guild, member, code):
    if is_blacklisted(member.id):
        return "❌ You are **blacklisted** and cannot redeem codes."
    existing = get_user_slot(member.id)
    if existing:
        return f"⚠️ You already have a slot in <#{existing['channelid']}>."
    redeems = load_json(REDEEMS_PATH)
    redeem_entry = None
    for r in redeems:
        if r["code"].upper() == code.upper():
            redeem_entry = r
            break
    if not redeem_entry:
        return "❌ Invalid redeem code."
    if redeem_entry["uses"] >= redeem_entry["max_uses"]:
        return "❌ This code has already been fully redeemed."
    if member.id in redeem_entry.get("redeemed_by", []):
        return "❌ You have already used this code."
    # Create the slot
    duration = redeem_entry["duration"]
    unit = redeem_entry["unit"]
    pings = redeem_entry["pings"]
    category = redeem_entry["category"]
    try:
        ch = await provision_slot(
            guild, member, duration, unit, pings, category, member.display_name, member.id
        )
    except ValueError as exc:
        return str(exc)
    dur_str = f"{duration}{unit}"
    # Update redeem usage
    redeem_entry["uses"] += 1
    redeem_entry["redeemed_by"].append(member.id)
    save_json(REDEEMS_PATH, redeems)

    add_to_history("redeemed", userid=member.id, channelid=ch.id, duration=dur_str)
    await send_log(
        guild,
        discord.Embed(
            title="📋 Code Redeemed",
            description=f"**User:** {member.mention}\n**Channel:** {ch.mention}\n**Duration:** {dur_str}",
            color=discord.Color.gold(),
            timestamp=datetime.datetime.now(),
        ),
    )
    return f"Your slot is ready: {ch.mention}"


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
async def redeems(ctx):
    """List all redeem codes."""
    data = load_json(REDEEMS_PATH)
    if not data:
        return await ctx.reply("ℹ️ No redeem codes exist.")
    lines = []
    for i, r in enumerate(data, 1):
        status = "✅" if r["uses"] < r["max_uses"] else "❌"
        dur = f"{r['duration']}{'d' if r['unit'] == 'd' else 'm'}"
        lines.append(
            f"`{i}.` {status} `{r['code']}` — {dur} | {r['uses']}/{r['max_uses']} uses | {r['pings']} pings"
        )
    e = discord.Embed(title=f"🎟️ Redeem Codes ({len(data)})", description="\n".join(lines), color=0x8A2BE2)
    e.set_footer(text="✅ = Available | ❌ = Fully used")
    try:
        for i in range(0, len(lines), 25):
            e.description = "\n".join(lines[i : i + 25])
            await ctx.author.send(embed=e)
    except discord.Forbidden:
        return await ctx.reply("Enable direct messages to receive your code list.")
    await ctx.reply("Code list sent privately.")


@bot.command()
@commands.has_role(STAFF_ROLE_ID)
@serialized
async def deleteredeem(ctx, code: str = None):
    """Delete a redeem code."""
    if not code:
        return await ctx.reply(f"❌ Usage: `{PREFIX}deleteredeem CODE`")
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass
    data = load_json(REDEEMS_PATH)
    new_data = [r for r in data if r["code"].upper() != code.upper()]
    if len(new_data) == len(data):
        return await ctx.reply("❌ Code not found.")
    save_json(REDEEMS_PATH, new_data)
    await ctx.reply("Code deleted.")
    logger.info(f"Redeem code deleted by {ctx.author}")


# Register persistent views on startup
@bot.event
async def on_connect():
    bot.add_view(SlotControls())
    bot.add_view(TicketCreateButton())
    bot.add_view(TicketCloseButton())


# ─── Run ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    token_ready = isinstance(TOKEN, str) and TOKEN.strip().lower() not in (
        "",
        "your_bot_token_here",
        "your_token_here",
    )
    if "--check" in sys.argv:
        print("Config directory:", Path.cwd())
        print("Token:", "present (not verified)" if token_ready else "missing")
        print("Server settings:", "run /setup" if missing else "present")
        print("Enable Server Members Intent and Message Content Intent in the Discord Developer Portal.")
        sys.exit(0 if token_ready and not missing else 1)
    if not token_ready:
        raise SystemExit("Set SLOTBOT_TOKEN in your environment before starting SlotBot.")
    logger.info("Starting SlotBot v3.0...")
    try:
        bot.run(TOKEN.strip(), log_handler=None)
    except discord.LoginFailure:
        raise SystemExit(
            "Discord rejected SLOTBOT_TOKEN. Check the bot token in the Developer Portal."
        ) from None
    except discord.PrivilegedIntentsRequired:
        raise SystemExit(
            "Enable Server Members Intent and Message Content Intent in Developer Portal → Bot, then restart."
        ) from None
