---
name: fluxer-api
description: Use when writing or debugging code that calls the Fluxer HTTP API (fluxer.com or a self-hosted instance), or when someone asks which Fluxer endpoint, permission, scope, rate limit or error code applies. Triggers include "Fluxer API", "Fluxer endpoint", /.well-known/fluxer, api.fluxer.app, INVALID_FORM_BODY, UNKNOWN_WEBHOOK, MISSING_PERMISSIONS, admin API, OAuth2 login with Fluxer.
license: MIT
---

# Fluxer API

Fluxer's API looks like Discord's, and that is the trap: names match while limits, features and some behaviour differ. Look facts up here instead of recalling them from Discord.

## Look it up

The script needs only Python 3.10 or newer and works offline. Paths are relative to this skill's folder.

```bash
python3 scripts/fluxer_api.py search ban member --bot      # find endpoints a bot can call
python3 scripts/fluxer_api.py show POST /channels/1/messages   # fields, auth, rate limit, docs link
python3 scripts/fluxer_api.py error MISSING_PERMISSIONS
python3 scripts/fluxer_api.py permissions VIEW_CHANNEL SEND_MESSAGES   # to an integer, or back
python3 scripts/fluxer_api.py snowflake 1501314400000098182
python3 scripts/fluxer_api.py discover chat.example.com    # an instance's addresses and features
```

`show ... --live HOST` prints the full request and response schema, with nested objects, from that instance's own OpenAPI document. Use it when a field's type names a schema, or when the instance may run another version than this index.

Without Python, read the tables in `references/endpoints/`. Start with [webhooks](references/endpoints/webhooks.md), [channels](references/endpoints/channels.md) (messages, threads and reactions are here), [guilds](references/endpoints/guilds.md) (members, roles and bans), [users](references/endpoints/users.md), [oauth2](references/endpoints/oauth2.md) or [admin-api](references/endpoints/admin-api.md).

## Base address

1. GET `/.well-known/fluxer` on the instance.
2. Use `endpoints.api_public`, then add `/v1` and the path. On fluxer.com that gives `https://fluxer.com/api/v1/...`.

Read the address from discovery, so the code also runs on self-hosted instances. IDs and tokens belong to one instance and mean nothing on another.

## Credentials

| Header value | For |
| --- | --- |
| `Bot TOKEN` | A bot account. The normal choice |
| `Bearer TOKEN` | An OAuth2 access token, limited to its scopes |
| `Admin KEY` | An Admin API key, only below `/v1/admin` |
| `TOKEN` | A person's own session. Use a bot instead where one can do the job |
| none | Webhook execution, where the URL holds the secret |

Prefixes are case-sensitive. The Gateway takes the bare token with no prefix. Repeated bad credentials can get an IP address banned, so stop on 401 and don't retry.

## Rules that catch people out

- **IDs are strings.** JSON numbers lose digits. The epoch is 2015-01-01, so Discord's snowflake maths works.
- **No trailing slash.** `/v1/channels/` returns 404.
- **429:** wait `retry_after` seconds from the body (it can be a fraction). When `global` is true, pause every request with that token. The global limit is 50 requests a second for each caller.
- **Match on `code`**, never on `message`, which is translated. A 400 `INVALID_FORM_BODY` has an `errors` array with the `path` of each bad field.
- **403 or 404 doesn't mean a bug.** Hidden things return 404. Check the bot's permissions in that channel first.
- **Limits differ per instance.** Read them from `limits` in discovery. The maximum in the schema is only a ceiling: it says 100 embeds where the default limit is 10.
- **No interactions.** There are no slash commands, buttons, menus or modals to call as of December 2026.
- **Mentions:** `allowed_mentions` left out allows every mention, except on webhooks. `{}` allows none.

More detail, including OAuth2 login, uploads and permission rules: [references/essentials.md](references/essentials.md).

## Before calling a real instance

Ask before any call that changes something people can see, such as sending, deleting, banning or editing roles, and before any Admin API write. Name the instance and what will change. Read tokens from an environment variable, keep them out of code, logs and chat, and tell the user to reset one that was exposed.

## If the index and reality disagree

The index comes from the Fluxer source at the commit in `data/index.json`. Trust the instance: check with `--live` or the linked docs page, and say which one you used.
