# The Gateway

For writing a client by hand or debugging a library. Official pages: [overview](https://docs.fluxer.com/gateway/overview/), [commands](https://docs.fluxer.com/gateway/commands/), [events](https://docs.fluxer.com/gateway/events/), [limits](https://docs.fluxer.com/gateway/limits-and-rate-limits/). Checked in December 2026.

## Connecting

1. Take the address from `GET /v1/gateway/bot` (bot token) or `endpoints.gateway`, and add `?v=1&encoding=json`.
2. Receive opcode 10 Hello. Send opcode 1 every `heartbeat_interval` milliseconds (41,250) with the last sequence you finished, or `null`.
3. Send opcode 2 Identify with the bare token and `properties` (`os`, `browser`, `device`). Do this within one interval.
4. Receive `READY` with a `session_id`. Communities start as unavailable and follow as `GUILD_CREATE`.
5. After a drop, connect again and send opcode 6 Resume with `token`, `session_id` and `seq` within 60 seconds. Missed events come first, then `RESUMED`.
6. On opcode 7, reconnect and resume. On opcode 9, Identify again. Fluxer always sends it with `false`.

Close with a code such as 4000 when you plan to resume. 1000 and 1001 end the session. If the server sends opcode 1, answer with a heartbeat at once.

## Opcodes a bot uses

| Op | Name | Direction |
| --- | --- | --- |
| 0 | Dispatch, an event with name `t`, data `d` and sequence `s` | from server |
| 1 | Heartbeat | both |
| 2 | Identify | to server |
| 3 | Presence Update | to server |
| 4 | Voice State Update | to server |
| 6 | Resume | to server |
| 7 | Reconnect | from server |
| 8 | Request Guild Members | to server |
| 9 | Invalid Session | from server |
| 10 | Hello | from server |
| 11 | Heartbeat ACK | from server |
| 12 | Gateway Error, a refused voice join | from server |

Opcode 5 and server-only opcodes close the connection when a client sends them.

## Close codes

| Code | Meaning | Reconnect? |
| --- | --- | --- |
| 4000 | Unknown error, or the server asked you to move | Yes, resume |
| 4001 | Unknown opcode | Fix the client |
| 4002 | Bad payload: over 16,384 bytes, not JSON, or a missing field | Fix the client |
| 4003 | Command before Identify, or no Identify in time | Yes, Identify first |
| 4004 | Bad token | **No.** Get a new token |
| 4005 | Identified twice | Fix the client |
| 4007 | Bad sequence | Yes, Identify again |
| 4008 | Rate limited | Yes, after a wait. The reason says which limit |
| 4009 | No heartbeat in time | Yes, resume |
| 4010 | Bad shard | **No.** Fix the pair |
| 4011 | Over 2,500 communities on this shard | **No.** Raise `shard_count` |
| 4012 | `v` isn't 1 | **No.** Fix the address |

## Limits

| What | Limit |
| --- | --- |
| Messages you send on a connection | 600 a minute |
| Session starts for each shard | 6 a minute |
| Identify and Resume from one IP address | 300 a minute |
| Presence updates | 5 per 20 seconds, the rest are dropped |
| Member requests (opcode 8) | 12 per 10 seconds, and a full list once per 30 seconds for each community |
| Replay after a drop | 4,096 events or about 16 MiB |

## Fewer and more events

- `ignored_events` in Identify takes up to 256 event names, such as `TYPING_START` and `PRESENCE_UPDATE`.
- `flags: 2` in Identify groups reactions into `MESSAGE_REACTION_ADD_MANY`. Bots always get thread, forum and stage events and need no flag for them.
- An event arrives only when the bot can see its channel. `INVITE_CREATE` needs `MANAGE_CHANNELS`, and `GUILD_AUDIT_LOG_ENTRY_CREATE` needs `VIEW_AUDIT_LOG`.

## Events bots use most

- **Messages:** `MESSAGE_CREATE`, `MESSAGE_UPDATE`, `MESSAGE_DELETE`, `MESSAGE_DELETE_BULK`, `MESSAGE_REACTION_ADD`, `MESSAGE_REACTION_REMOVE`, `MESSAGE_POLL_VOTE_ADD`, `CHANNEL_PINS_UPDATE`, `TYPING_START`
- **Members:** `GUILD_MEMBER_ADD`, `GUILD_MEMBER_UPDATE`, `GUILD_MEMBER_REMOVE`, `GUILD_MEMBERS_CHUNK`, `GUILD_BAN_ADD`, `GUILD_BAN_REMOVE`, `PRESENCE_UPDATE`
- **Communities:** `GUILD_CREATE`, `GUILD_UPDATE`, `GUILD_DELETE`, `GUILD_ROLE_CREATE`, `GUILD_ROLE_UPDATE`, `GUILD_ROLE_UPDATE_BULK`, `GUILD_ROLE_DELETE`, `GUILD_EMOJIS_UPDATE`, `GUILD_STICKERS_UPDATE`, `GUILD_AUDIT_LOG_ENTRY_CREATE`
- **Channels:** `CHANNEL_CREATE`, `CHANNEL_UPDATE`, `CHANNEL_UPDATE_BULK`, `CHANNEL_DELETE`, `THREAD_CREATE`, `THREAD_UPDATE`, `THREAD_DELETE`, `INVITE_CREATE`, `INVITE_DELETE`, `WEBHOOKS_UPDATE`
- **Voice:** `VOICE_STATE_UPDATE`, `VOICE_SERVER_UPDATE`, `STAGE_INSTANCE_CREATE`, `STAGE_INSTANCE_DELETE`

`GUILD_CREATE` also fires for every community at start-up. Don't treat each one as a new join.

Its data isn't flat as on Discord: name, owner and settings sit in `properties`, next to `id`, `roles`, `channels` and `members`.

## Sharding

A community lives on shard `(guild_id >> 22) % shard_count`. Send `shard: [id, count]` in Identify. Direct messages go only to shard 0.
