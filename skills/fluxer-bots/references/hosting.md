# Hosting a bot

A small bot runs in 256 MB of memory and needs no open ports, because it connects out to Fluxer.

## Docker

`Dockerfile` for the JavaScript template:

```dockerfile
FROM node:22-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
CMD ["node", "bot.js"]
```

For Python:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER nobody
CMD ["python", "-u", "bot.py"]
```

`compose.yaml`:

```yaml
services:
  bot:
    build: .
    env_file: .env
    restart: unless-stopped
    read_only: true
    tmpfs: /tmp
    cap_drop: [ALL]
```

Put `.env`, `.git` and `node_modules` in `.dockerignore`, so the token doesn't end up in the image. `npm ci` needs a `package-lock.json`, which `npm install` makes.

## systemd

`/etc/systemd/system/fluxer-bot.service`:

```ini
[Unit]
Description=Fluxer bot
After=network-online.target
Wants=network-online.target

[Service]
DynamicUser=yes
WorkingDirectory=/opt/fluxer-bot
EnvironmentFile=/etc/fluxer-bot.env
ExecStart=/usr/bin/node bot.js
Restart=on-failure
RestartSec=15
ProtectSystem=strict
ProtectHome=yes
NoNewPrivileges=yes

[Install]
WantedBy=multi-user.target
```

Make `/etc/fluxer-bot.env` readable only by root. `RestartSec=15` keeps a crashing bot under the limit of 6 starts a minute.

## Before going live

- The token is only in the environment, not in the repository or the image. If it ever was, reset it: the old one stops at once.
- The bot has only the permissions it uses.
- Errors are logged without tokens or message text.
- It stops on SIGTERM and closes its connection.
- Someone gets told when it is down.
- Exactly one copy runs. Two copies with one token both answer every command.
- If the bot runs on the same machine as a self-hosted instance, it still uses the public address from discovery.
