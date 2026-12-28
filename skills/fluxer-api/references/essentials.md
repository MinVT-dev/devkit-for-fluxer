# API essentials

Checked against the Fluxer docs and source in December 2026. Links go to the official page for each topic.

## Discovery

`GET https://INSTANCE/.well-known/fluxer` needs no credentials. Useful parts:

| Field | Use |
| --- | --- |
| `endpoints.api_public` | Base address of the API for third-party code |
| `endpoints.gateway` | WebSocket address, add `?v=1&encoding=json` |
| `endpoints.media` | Avatars, icons and other stored images |
| `endpoints.webapp` | The app, for message and authorisation links |
| `features.self_hosted` | Whether it is a self-hosted instance |
| `limits` | Message length, attachments, embeds and so on, by account and community |
| `version` | The Fluxer release the instance runs |

Every instance also serves its OpenAPI 3.1 document at `/v1/openapi.json`. [Docs](https://docs.fluxer.com/http-api/instance/)

## Requests

- JSON with `Content-Type: application/json`. Files go in `multipart/form-data`, with the JSON in `payload_json` and each file in `files[n]`, where `n` matches the `id` of an entry in `attachments`.
- `X-Audit-Log-Reason` adds a reason to the audit log on endpoints that `show` marks for it.
- `nonce` on a message makes a retry safe. The same nonce in the same channel within 5 minutes returns the first message.
- Browsers can call only webhook execution, discovery and similar public routes from other sites. Everything else needs your own server.

## Permissions

Permissions are a 64-bit mask sent as a decimal string. JavaScript needs `BigInt` for it.

1. Start with the everyone role, whose ID is the guild ID, and add each of the member's roles.
2. `ADMINISTRATOR` and guild ownership grant everything and skip the rest.
3. Apply the channel's overwrites: everyone role, then the member's roles together, then the member. Deny comes before allow at each step.

A member can manage only roles below their highest one, even with `MANAGE_ROLES`. The same goes for a bot, so move its role up. Bits differ from Discord's in places, so use `fluxer_api.py permissions`. [Docs](https://docs.fluxer.com/http-api/permissions/)

## Rate limits

| Limit | Value |
| --- | --- |
| Global | 50 requests a second for each session, bot, key or application |
| Send a message | 20 per 10 seconds in each channel |
| Execute a webhook | 60 a minute for each webhook, outside the global limit |

`show` gives the limit and bucket of each endpoint. Bots and webhooks also get `X-RateLimit-Remaining` on successful responses, so slow down before it reaches 0. Slowmode is separate: 400 `SLOWMODE_RATE_LIMITED`, and bots are exempt. [Docs](https://docs.fluxer.com/topics/rate-limits/)

## Sign in with Fluxer (OAuth2)

1. Create an application under "Applications" in user settings and add your redirect address. It must be HTTPS, or HTTP on localhost.
2. Send the browser to `/v1/oauth2/authorize` with `response_type=code`, `client_id`, `redirect_uri`, `scope` and a random `state`. Add `code_challenge` with `code_challenge_method=S256`; `plain` is refused.
3. Check `state`, then POST the code to `/v1/oauth2/token` from your server. A code lasts 10 minutes and works once.
4. Call the API with the access token, which lasts 7 days. The refresh token lasts 30 days and works once: store the new one from each refresh.

| Scope | Gives |
| --- | --- |
| `identify` | ID, name and avatar |
| `email` | Email address, only together with `identify` |
| `guilds` | The communities the person is in |
| `connections` | Linked accounts |
| `bot` | Adds the application's bot to a community |

[Docs](https://docs.fluxer.com/http-api/oauth2/)

## Admin API

Routes below `/v1/admin` take `Authorization: Admin KEY`. The key and the person who made it both need the ACL that `show` prints. Actions land in the admin audit log. Give a key only the ACLs its job needs. [Docs](https://docs.fluxer.com/admin-api/)
