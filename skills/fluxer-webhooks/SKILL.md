---
name: fluxer-webhooks
description: Use when posting to a Fluxer channel through a webhook, connecting GitHub, Slack-style tools, Instatus or CI to Fluxer, moving a Discord webhook to Fluxer, or fixing webhook errors such as CANNOT_SEND_EMPTY_MESSAGE, INVALID_API_ORIGIN, INVALID_FORM_BODY or UNKNOWN_WEBHOOK. Also for building Fluxer embeds.
license: MIT
---

# Fluxer webhooks

A webhook posts into one channel without a bot. Anyone who has its URL can post, edit its messages and delete it, so the URL is a password.

## Pick the route

| Source | What to do |
| --- | --- |
| Your own script or CI | POST JSON to the webhook URL |
| GitHub repository events | Add `/github` to the URL, set it as the repository's webhook with content type `application/json` |
| A tool with a Slack webhook setting | Add `/slack` to the URL |
| A tool with a Discord webhook setting | Paste the Fluxer URL. It works if the tool sends only `content`, `embeds`, `username` and `avatar_url` and accepts other hosts |
| Instatus | Add `/instatus` to the URL |
| Reading messages or reacting to them | A webhook can't. Use a bot |

Someone with "Manage webhooks" makes one in "Community settings", under "Webhooks". Discord webhook URLs don't work on Fluxer.

## Send and test

`scripts/fluxer_webhook.py` checks a message against Fluxer's limits before it sends, waits out rate limits and never posts twice on a retry. It needs only Python 3.10 or newer. It reads the URL from `FLUXER_WEBHOOK_URL` and never prints it. Paths are relative to this skill's folder.

```bash
python3 scripts/fluxer_webhook.py check message.json
python3 scripts/fluxer_webhook.py send message.json --dry-run
python3 scripts/fluxer_webhook.py send --content "Deploy finished" --file report.txt
python3 scripts/fluxer_webhook.py edit MESSAGE_ID --content "Deploy failed"
```

`check` and `--dry-run` send nothing. People see a real send, so ask first unless the user already told you to post it, and prefer a test channel.

## Message body

```json
{
  "username": "Deploys",
  "content": "Version 2.4.0 is live",
  "embeds": [
    {
      "title": "2.4.0",
      "url": "https://example.com/releases/2.4.0",
      "description": "Fixes the upload error.",
      "color": 4604377,
      "fields": [{"name": "Took", "value": "3 minutes", "inline": true}],
      "timestamp": "2026-12-28T12:00:00Z"
    }
  ],
  "allowed_mentions": {"parse": []}
}
```

- `color` is an integer, not `"#4641d9"`.
- There are no `components`: Fluxer has no buttons or menus yet.
- Left alone, only user mentions notify. For a role, send `"allowed_mentions": {"roles": ["ROLE_ID"]}`. For everyone, `{"parse": ["everyone"]}`. Don't combine `parse` with `users` or `roles`.
- Put text from outside, such as commit messages or form input, in a message with `"allowed_mentions": {"parse": []}`.
- The answer is an empty 204. Add `?wait=true` to get the message and its ID.
- In a forum, send `thread_name` for a new post or `?thread_id=` for an existing one.

All limits, errors and the GitHub event list: [references/payloads.md](references/payloads.md).

## In your own code

1. Read the URL from the environment or a secret store.
2. Send `nonce`, a new random string of up to 32 characters for each message, and reuse it when you retry.
3. On 429, wait `retry_after` seconds. The limit is 60 messages a minute for each webhook.
4. On 404 `UNKNOWN_WEBHOOK`, stop: it was deleted.
5. Call it from a server. A page open in a browser would show the URL to every visitor.

If a URL leaks, delete the webhook and make a new one. The token can't be changed.
