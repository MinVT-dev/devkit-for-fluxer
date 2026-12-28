# Hosting the status page

It has to stay up when the chat is down. Another company or at least another server, and preferably another DNS provider and domain.

## GitHub Pages

Free, off your server, and it sends `Access-Control-Allow-Origin: *`. A public repository also shows your incident history in its commits.

1. Make a repository with `status_page.py` and the `status` folder. Add `status/public/` to `.gitignore`.
2. In the repository's settings, open "Pages" and choose "GitHub Actions" as source. Set your domain there.
3. Copy [../assets/status.yml](../assets/status.yml) to `.github/workflows/status.yml` and change the address in it.
4. After the first run, use `verify`.

For an incident, run the `incident` command and push `status/events.json`. The push publishes it.

Good to know:

- Scheduled runs come every 5 minutes at best, and often later. The page warns visitors when its last check is over 30 minutes old.
- GitHub turns schedules off after 60 days without activity in a public repository. It sends an email first.
- Earlier results come from the published page itself (`--state-from`), so the workflow commits nothing.

## Another server

Copy the script and the `status` folder. A systemd timer runs the check.

`/etc/systemd/system/fluxer-status.service`:

```ini
[Unit]
Description=Check Fluxer and rebuild the status page

[Service]
Type=oneshot
User=status
ExecStart=/usr/bin/python3 /srv/status/status_page.py check /srv/status/status
```

`/etc/systemd/system/fluxer-status.timer`:

```ini
[Unit]
Description=Check Fluxer every minute

[Timer]
OnCalendar=minutely
AccuracySec=5s

[Install]
WantedBy=timers.target
```

Caddy:

```text
status.example.com {
	root * /srv/status/status/public
	header /api/* Access-Control-Allow-Origin *
	header /api/* Cache-Control "public, max-age=30"
	file_server
}
```

nginx:

```nginx
server {
    listen 443 ssl;
    server_name status.example.com;
    root /srv/status/status/public;
    location /api/ {
        add_header Access-Control-Allow-Origin "*" always;
        add_header Cache-Control "public, max-age=30";
    }
}
```

## Cloudflare Pages or Netlify

Publish `status/public`. The script writes a `_headers` file that both read. Run the checks elsewhere, such as in GitHub Actions, and deploy after each one.

## What to check

| Service | Check |
| --- | --- |
| Web app | `https://chat.example.com/_health` |
| API | `https://chat.example.com/api/v1/_health` |
| Live updates | WebSocket to `endpoints.gateway`, passes when it opens |
| Files | `http` check on a small file in a public channel or an avatar, from `endpoints.media` |
| Voice, email | No simple check from outside. Leave `check` out and update by hand |

A check in `config.json` can have `timeout` in seconds and `expect`, a text that must be in the answer. `fail_after` sets how many failures in a row open an incident, and `impact` on a service sets how serious that is.

The checks come from one place. When only that place has a network problem, the page shows an outage that nobody else has. Close it with `incident update ID --state resolved` and a short note. An automatic incident then stays closed, and the next outage opens a new one. When the page runs on GitHub, add `--state-from https://status.example.com/api/state.json` so the command can find it, and push `status/events.json`.
