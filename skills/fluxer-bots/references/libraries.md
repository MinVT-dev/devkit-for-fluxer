# Libraries and tools

Versions and dates were checked on 28 December 2026. "Last change" is the newest commit on the main branch. Only the Dart SDK is made by the Fluxer team. The community keeps the full list at [awesome-fluxer](https://github.com/awesome-fluxer/awesome-fluxer).

## Libraries

| Language | Library | Last change | Notes |
| --- | --- | --- | --- |
| JavaScript, TypeScript | [@fluxerjs/core](https://github.com/fluxerjs/core) 3.5.0 | 2026-12-06 | Close to discord.js. Node 22.13 or newer. Voice, sharding, discovery. [Docs](https://fluxer.js.org/) |
| JavaScript, TypeScript | [Fluxerly.js](https://github.com/NeonTechSpace/Fluxerly.js) | 2026-12-28 | Typed errors, command routing, in-memory testing |
| JavaScript, TypeScript | [Talos](https://github.com/tinsever/talos) 0.3.0 | 2026-10-02 | No runtime dependencies |
| JavaScript, TypeScript | [fluxer.ts](https://github.com/zeroxs/fluxer.ts) 0.4.0 | 2026-08-17 | Types generated from the OpenAPI document |
| Python | [fluxer.py](https://github.com/akarealemil/fluxer.py) 0.4.2 | 2026-03-30 | Like discord.py. Python 3.10 or newer. See its limits below |
| Go | [fluxer-go](https://github.com/invaliduser231/fluxer-go) | 2026-10-25 | Voice, state cache, fake server for tests |
| Go | [FluxerGo](https://github.com/fluxergo/fluxergo) | 2026-03-16 | Fork of DisGo |
| Rust | [fluxer-neptunium](https://github.com/PilkeySEK/fluxer-neptunium) 0.10.4 | 2026-12-22 | API, gateway and a bot framework |
| Rust | [Fluxer.RUST](https://github.com/DeviMorris/Fluxer.RUST) 0.3.1 | 2026-03-05 | API, gateway and voice |
| C# | [Fluxify](https://github.com/Eschryn/Fluxify) | 2026-10-06 | .NET library |
| C# | [JJConsulting.Fluxer](https://github.com/JJConsulting/Fluxer) | 2026-12-09 | Admin API client and an MCP server |
| Java | [JFA](https://github.com/Fluxer-JFA/JFA) | 2026-05-19 | Fork of JDA |
| Dart | [Fluxer Dart SDK](https://github.com/fluxerapp/dart_sdk) | 2026-12-28 | Official |

Avoid `fluxer.js-sdk` on npm, which has had no release since February 2026, and the npm package named just `fluxer`, which is an unrelated project from 2016. Check any package's repository before you install it.

### Limits of fluxer.py 0.4.2

- It can't send `allowed_mentions`. Break up `@` in text you repeat, as the template does.
- It matches commands by their first letters, so `!pingpong` runs `ping`. It tries longer names first.
- `intents` does nothing on Fluxer.
- `api_url` must end in `/v1`.

## Without a library

Fluxer serves an OpenAPI 3.1 document at `/v1/openapi.json`, so a generator can make a client for the HTTP API in most languages. The Gateway still needs hand-written code, see [gateway.md](gateway.md).

## Tools

| Tool | For |
| --- | --- |
| [Fluxer docs](https://docs.fluxer.com/) | API, Gateway and self-hosting reference |
| [Fluxer Developers](https://fluxer.gg/fluxer-developers) | Asking the Fluxer team and other developers |
| [Fluxer Feedback](https://feedback.fluxer.com/) | Reporting bugs. GitHub issues are closed |
| [Embed Generator](https://message.style/docs/features/fluxer) | Making webhook messages by hand |
| [Bifröst](https://github.com/KartoffelChipss/bifrost) | Bridging Discord and Fluxer |
| [fluxer.host](https://fluxer.host/) | Free community hosting for bots |

The last three are made by the community. A hosting service can read your bot's token, so use a separate bot for tests.
