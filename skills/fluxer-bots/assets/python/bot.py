"""A Fluxer bot with prefix commands. Set FLUXER_BOT_TOKEN, see .env.example."""
import json
import logging
import os
import sys
import urllib.request

import fluxer

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bot")

TOKEN = os.getenv("FLUXER_BOT_TOKEN")
INSTANCE = os.getenv("FLUXER_INSTANCE", "https://fluxer.com").rstrip("/")
PREFIX = os.getenv("PREFIX", "!")


def discover(instance: str) -> str:
    """The API address of any instance, so the same code runs on fluxer.com and self-hosted ones."""
    request = urllib.request.Request(f"{instance}/.well-known/fluxer", headers={"User-Agent": "my-fluxer-bot"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)["endpoints"]["api_public"].rstrip("/") + "/v1"


def quiet(text: str) -> str:
    """Stop repeated text from pinging people: fluxer.py 0.4 can't send allowed_mentions."""
    return text.replace("@", "@\u200b")


bot = fluxer.Bot(command_prefix=PREFIX, api_url=discover(INSTANCE))


@bot.event
async def on_ready() -> None:
    log.info("Ready as %s on %s", bot.user.username if bot.user else "?", INSTANCE)


@bot.command()
async def ping(ctx: fluxer.Message) -> None:
    await ctx.reply("Pong")


@bot.command()
async def say(ctx: fluxer.Message, *, text: str = "") -> None:
    await ctx.reply(quiet(text) or f"Usage: {PREFIX}say TEXT")


@bot.command()
@fluxer.checks.has_permission(fluxer.Permissions.MANAGE_MESSAGES)
async def modcheck(ctx: fluxer.Message) -> None:
    await ctx.reply("You can manage messages here.")


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("Set FLUXER_BOT_TOKEN, see .env.example")
    bot.run(TOKEN)
