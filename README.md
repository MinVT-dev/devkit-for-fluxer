# Dev Kit for Fluxer

Five skills that help Claude and other coding agents build on [Fluxer](https://fluxer.com), the open source chat app, and run your own instance of it.

Fluxer looks a lot like Discord, so agents tend to guess. They write slash commands Fluxer doesn't have, set intents it ignores and get the limits wrong. These skills give them checked facts and tested tools instead.

| Skill | What it does |
| --- | --- |
| [`fluxer-api`](skills/fluxer-api/SKILL.md) | Looks up all 731 endpoints, 692 error codes and every permission, offline or from your own instance |
| [`fluxer-bots`](skills/fluxer-bots/SKILL.md) | Starts, ports, fixes and hosts bots, with templates in JavaScript and Python |
| [`fluxer-webhooks`](skills/fluxer-webhooks/SKILL.md) | Checks and sends webhook messages, and connects GitHub, Slack-style tools and CI |
| [`fluxer-instance-pages`](skills/fluxer-instance-pages/SKILL.md) | Makes terms, privacy, guidelines, contact, security and about pages for your instance |
| [`fluxer-status-page`](skills/fluxer-status-page/SKILL.md) | Makes a status page whose incidents show up inside the Fluxer app |

## Install

In Claude Code:

```text
/plugin marketplace add MinVT-dev/devkit-for-fluxer
/plugin install devkit-for-fluxer@devkit-for-fluxer
```

For one skill, or another agent, copy its folder from `skills` into your agent's skills folder, such as `.claude/skills`. Each one works alone.

The scripts need Python 3.10 or newer and nothing else.

## Ask for what you need

- "Make a Fluxer bot that welcomes new members"
- "Port this discord.py bot to Fluxer"
- "Which permissions does my bot need to time someone out?"
- "Post our GitHub releases to a Fluxer channel"
- "I run a Fluxer server for my club. Make the terms and privacy policy"
- "Set up a status page for chat.example.com"

You can also use the scripts yourself:

```bash
python3 skills/fluxer-api/scripts/fluxer_api.py show POST /channels/1/messages
```

## Pages for your instance

Fluxer's own terms and privacy policy cover only fluxer.com. If you host an instance, you need your own. The builder reads your instance's public settings, asks for what it can't know, and writes pages that match how you really run it.

![A privacy policy page for an example instance, with a table of what is stored and why](docs/images/privacy.png)

Pages stay marked as drafts until you have read them and say they're right. They're a good start, not legal advice.

## Status inside the app

Fluxer's apps can show your incidents and planned maintenance, but only from a page in the right format. This one is, and `verify` tells you why if the app stays silent.

![A status page showing one open incident, planned maintenance and 90 days of checks for three services](docs/images/status.png)

## Is it safe?

There are no hooks, background processes or servers, and nothing is collected. The scripts contact only the addresses you give them, and the webhook tool never prints your webhook's URL. [SECURITY.md](SECURITY.md) lists what each script reads and writes.

## Out of date?

Fluxer changes fast. A monthly workflow compares the endpoint index with Fluxer's source and proposes an update, and the `--live` option reads your instance directly. If something is wrong, please open an issue or [send a fix](CONTRIBUTING.md).

## Licence

[MIT](LICENSE). This is a community project, not made or endorsed by Fluxer Platform AB. See [NOTICE](NOTICE.md).
