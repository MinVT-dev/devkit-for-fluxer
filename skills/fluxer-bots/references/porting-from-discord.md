# Porting a Discord bot to Fluxer

Checked in December 2026. Many bots port with small changes. One built on slash commands, buttons or modals needs its commands rewritten.

## What changes

| On Discord | On Fluxer |
| --- | --- |
| Application in the Developer Portal | "Applications" in user settings, on the instance the bot will live on. New ID and token |
| `discord.com/api/v10` | `endpoints.api_public` from `/.well-known/fluxer`, then `/v1` |
| `gateway.discord.gg/?v=10` | `endpoints.gateway`, then `?v=1&encoding=json` |
| Slash commands, buttons, menus, modals | Not there yet. Prefix commands and reactions |
| Gateway intents, message content intent | None. Fluxer ignores `intents`, and message text is always included. Drop events you don't need with `ignored_events` |
| `zlib-stream` compression | `zstd-stream`, or none |
| `GUILD_CREATE` with a flat guild object | Name, owner and settings are in `properties` |
| 2,000 characters in a message | Bots get at least 4,000 |
| All IDs | Different. Users, roles, channels and emoji have new IDs |
| `cdn.discordapp.com` | `endpoints.media` |
| `discord.gg` invites | `endpoints.invite` |
| Voice over Discord's protocol | LiveKit or Fluxer's own voice server. Use a library with voice support. Fluxer's own voice server refuses every bot for now, so music bots work only in LiveKit calls |

What stays: the `Bot` prefix, snowflakes with the 2015 epoch, most object fields, embeds, permission bits up to about 40, opcodes 0 to 11 and the shard formula.

## Steps

1. List every use of interactions, components, intents, autocomplete, scheduled events, auto moderation and voice. Those need a decision. Show the user the list before you rewrite anything.
2. Swap the library:
   - **discord.js** to `@fluxerjs/core`. Same shape, other names in places. Its [guide for discord.js users](https://fluxer.js.org/guides/from-discordjs/) maps them.
   - **discord.py** to `fluxer.py`. Commands take `ctx`, which is the message itself.
   - **JDA** to JFA, and **DisGo** to FluxerGo, which are forks.
3. Turn each slash command into a prefix command. Options become words after the command, so check their type and number yourself, and answer with a usage line when they're wrong. An ephemeral reply has no match: send a direct message or a short reply.
4. Turn buttons into reactions, or into a second command.
5. Move stored data to the new IDs. Map by name with a person checking it, or start clean. Never reuse Discord IDs.
6. Check mentions. `allowed_mentions` works the same, but not every library can send it.
7. Test in a private community, then run both bots side by side. Each needs its own token and data.

## Before you copy a Discord community's data

Members agreed to Discord and that bot, not to a copy elsewhere. Ask the community's owner first, move only what is needed, and don't publish old messages without the authors' knowledge.
