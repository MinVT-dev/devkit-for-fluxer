---
name: fluxer-bots
description: Use when building, porting, hosting or debugging a bot for Fluxer, or choosing a Fluxer library (fluxer.js, fluxer.py, Go, Rust, .NET, Java, Dart). Triggers include "Fluxer bot", @fluxerjs/core, fluxer.py, porting a Discord bot, slash commands on Fluxer, the Fluxer Gateway, close codes 4004, 4008, 4011 or 4012, and bots that connect but don't answer.
license: MIT
---

# Fluxer bots

A Fluxer bot is a Discord-style bot with one big difference: **there are no slash commands, buttons, menus or modals** as of December 2026. Fluxer plans them for the first half of 2027. Until then, commands are messages with a prefix, such as `!ping`. Don't write interaction handlers, and tell the user early if their idea depends on them.

## New bot

1. **Language.** Use what the user knows. Without a preference, take JavaScript with `@fluxerjs/core`, the most complete and active library. Others: [references/libraries.md](references/libraries.md).
2. **Copy the template** from `assets/javascript` or `assets/python` in this skill's folder. Both read the instance's address from discovery, check permissions, ignore other bots and never ping people by accident.
3. **Token.** The user opens "Applications" in their user settings, creates an application and puts the bot token in `.env`. Never ask for the token in chat. Add `.env` to `.gitignore` before the first commit.
4. **Invite.** Open `WEBAPP/oauth2/authorize?client_id=APP_ID&scope=bot&permissions=NUMBER`, where `WEBAPP` is `endpoints.webapp` from the instance's `/.well-known/fluxer`. Whoever opens it needs "Manage community".
5. **Run it** and send `!ping` in a test community.

Ask only for the permissions the bot uses. A chat bot needs 68608: `VIEW_CHANNEL`, `SEND_MESSAGES` and `READ_MESSAGE_HISTORY`. Avoid `ADMINISTRATOR`. Add the numbers for what else it does:

| Permission | Add |
| --- | --- |
| `ADD_REACTIONS` | 64 |
| `EMBED_LINKS` | 16384 |
| `ATTACH_FILES` | 32768 |
| `MANAGE_MESSAGES` | 8192 |
| `KICK_MEMBERS` | 2 |
| `BAN_MEMBERS` | 4 |
| `MODERATE_MEMBERS` (time out) | 1099511627776 |
| `MANAGE_ROLES` | 268435456 |

The fluxer-api skill has the rest and can add them up. Whoever invites the bot can give only permissions they have.

Install libraries with the version the template pins, then check the library's own docs for the method you need. These libraries change fast, so don't guess method names from discord.js or discord.py.

## Porting from Discord

Read [references/porting-from-discord.md](references/porting-from-discord.md) first. In short: new application and token, new addresses, prefix commands in place of interactions, and no intents.

## The bot is quiet

Check in this order:

| Sign | Likely cause |
| --- | --- |
| Close code 4004 | Wrong token, or a token from another instance. Send it to the Gateway without `Bot ` |
| Close code 4012 | `v=1` is missing from the Gateway address |
| Close code 4011 | Over 2,500 communities on one shard. Add shards |
| Close code 4008 | Too many connections, messages or restarts. 6 starts a minute for each shard |
| Ready, but no messages | The bot's role lacks `VIEW_CHANNEL` there. There are no intents to turn on |
| Gets messages, can't answer | `MISSING_PERMISSIONS`: check `SEND_MESSAGES` and the channel's overwrites |
| Can't change a member or role | The bot's highest role must be above theirs |
| Can't join a call | `VOICE_E2EE_REQUIRED`: the call runs on Fluxer's own voice server, which refuses every bot for now |
| A mention pings nobody, or everybody | Look at `allowed_mentions` |

All codes and the connection steps: [references/gateway.md](references/gateway.md).

## Running it for real

[references/hosting.md](references/hosting.md) has Docker and systemd setups. One process for each shard, restart on failure, and stop retrying on 4004, 4010 and 4012, because those never fix themselves.

A bot that stores messages or member data needs its own privacy notice, and should store as little as it can.

Ask before running a bot command that bans, deletes, changes roles or posts to a real community.
