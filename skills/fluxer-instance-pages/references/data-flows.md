# What a self-hosted instance stores and sends

Facts for `site.json`, checked against the Fluxer docs and source in December 2026. The names in capitals are settings of the instance. An admin can also have changed some of these in the admin panel, which wins over the setting.

## How long data stays

| `site.json` | Setting | Default |
| --- | --- | --- |
| `retention.deletion_grace_days` | `FLUXER_DELETION_GRACE_PERIOD_HOURS` | 336 hours, 14 days |
| `retention.last_ip_days` | `FLUXER_LAST_ACTIVE_IP_RETENTION_DAYS` | 90 days |
| `retention.session_ip_days` | `FLUXER_SESSION_IP_RETENTION_DAYS` | Not set: kept as long as the session exists |
| `retention.report_days` | `FLUXER_REPORT_RETENTION_DAYS` | 365 days |
| `retention.server_log_days` | None. Set by Docker, journald or the proxy | Often no limit |
| `hosting.backup_days` | `FLUXER_BACKUP_SCHEDULE` and `FLUXER_BACKUP_KEEP` | Off. When on, the newest 7 are kept |

- 30 days for session addresses is a good choice, and is what fluxer.com uses.
- For backups, count the days until the last copy is gone, off-site copies included. 7 daily backups that are copied to a store which keeps them 30 days means 37 days.
- Docker keeps container logs without a limit unless `max-size` and `max-file` are set. For journald, look at `MaxRetentionSec`. Check the reverse proxy's access log too, since it holds IP addresses.
- `disk_encrypted`: Fluxer doesn't encrypt its volume. It is true only with something like LUKS or encryption by the hosting company.
- `backups_encrypted`: Fluxer's backups aren't encrypted and contain every password and key. It is true only if something encrypts them afterwards.

## Who else gets data

On by default:

| Connection | What it means for the policy |
| --- | --- |
| Link previews fetch pages that people post | `features.link_previews` |
| Voice asks `stun.l.google.com` for the server's address | It carries no user data. `FLUXER_LIVEKIT_STUN_PRIMARY` changes it |
| Let's Encrypt issues the certificate | No user data |

Only when set up:

| `site.json` | Turned on by | Shown in discovery |
| --- | --- | --- |
| `email_provider` | `FLUXER_EMAIL_SMTP_HOST` | Only that email is on |
| `push_relay` | The push relay notice in the setup wizard or admin panel | Yes, when the instance reports a relay address |
| `own_push` | `FLUXER_PUSH_APNS_ENABLED` or `FLUXER_PUSH_FCM_ENABLED` | No |
| `gif_search` | A Klipy API key | Yes |
| `youtube_previews` | A YouTube API key | Yes |
| `bluesky` | Bluesky account linking | Yes |
| `sso_provider` | Single sign-on | Only that it is on |
| `payments` | `FLUXER_STRIPE_ENABLED` | Yes |
| `geoip` | `FLUXER_GEOIP_DB_PATH`. The lookup runs on the server itself | No |
| `breached_password_check` | `FLUXER_BREACHED_PASSWORD_CHECK_ENABLED` | No |
| `file_hash_check` | `FLUXER_BLOCKLIST_FEEDS_ENABLED` | No |
| `uploads_provider` | `FLUXER_S3_ENDPOINT` pointing at another company | No |

Ask about everything marked "No", and about services in front of the instance, such as Cloudflare. A proxy or tunnel company sees IP addresses and, when it handles the certificate, the traffic. Add it to the table in `privacy.md`.

## What admins can see

Messages, files and calls aren't end-to-end encrypted, so whoever controls the server can technically read them. Actions in the admin panel land in the admin audit log. The policy says both.

## Requests from people

- **A copy of their data:** "Export my data" in the app makes an archive that can be downloaded for 7 days.
- **Deletion:** "Account" in the app, or the admin panel. Copies in backups go when the backup expires.
- **Bans:** a community ban keeps a keyed hash of the email address, and of the last IP address for 90 days.
- **Legal hold:** the `LEGAL_HOLD` flag keeps an account's IP data past the normal periods.

Before answering by email, check that the request comes from the account's own address.
