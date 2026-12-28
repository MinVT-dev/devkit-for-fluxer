# Design

Why the project looks the way it does. December 2026.

## Goal

Someone who builds on Fluxer, or runs an instance, gets right answers and working files from their coding agent. Without help, agents assume Fluxer is Discord: they write slash commands, set intents and guess limits. Agents also copy fluxer.com's policies for self-hosted instances, although those cover only fluxer.com.

## Approaches

| Approach | For | Against |
| --- | --- | --- |
| One large skill | Simple | Loads bot, legal and status text for every question. Skill directories ask for one job per skill |
| MCP server | Live answers | Something to install, run and trust, for data that fits in one file |
| **Five separate skills with scripts** | Each loads only when needed and works alone | A little repeated code |

We chose the third. A folder can be copied by itself, so the skills share no files.

## Decisions

- **Generated facts.** The endpoint index comes from Fluxer's OpenAPI documents and docs through `scripts/build_index.py`. Nobody types limits by hand. A monthly workflow updates it.
- **The instance wins.** Every instance serves its own OpenAPI document, so `--live` can check the exact version somebody runs.
- **Facts before policy text.** The page builder refuses to run while facts are missing, marks pages as drafts until a person has reviewed them, and lists the promises they make.
- **A status page the apps can read.** The format isn't documented, so it is written down with its source, and `verify` applies the same rules as Fluxer.
- **Nothing to install.** Python's standard library only. No hooks, no MCP server, no data collection.
- **People decide.** Skills ask before they post, change or publish something others can see.

## Left out

- A bot template for every language. Two that are tested end to end beat six that aren't.
- Slash command helpers, until Fluxer has slash commands.
- Automatic posting of incidents to the instance, since that is what's down.
- Translations of the policies. They need a native speaker, and often a lawyer.
