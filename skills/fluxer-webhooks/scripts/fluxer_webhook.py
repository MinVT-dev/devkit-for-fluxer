#!/usr/bin/env python3
"""Check, send, edit and delete Fluxer webhook messages.

The webhook URL is a secret, so it is read from the FLUXER_WEBHOOK_URL environment
variable and never printed. It is the only address this script contacts.

    fluxer_webhook.py check payload.json
    fluxer_webhook.py send --content "Deploy finished" --dry-run
    fluxer_webhook.py send payload.json --file report.txt
    fluxer_webhook.py edit MESSAGE_ID --content "Deploy failed"
    fluxer_webhook.py delete MESSAGE_ID
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlencode, urlsplit

VARIABLE = "FLUXER_WEBHOOK_URL"
KNOWN = {
    "content", "embeds", "attachments", "message_reference", "allowed_mentions", "flags", "favorite_meme_id",
    "favorite_item_id", "sticker_ids", "tts", "nonce", "username", "avatar_url", "thread_name", "applied_tags", "poll",
}
EMBED_KEYS = {"url", "title", "color", "timestamp", "description", "author", "image", "thumbnail", "footer", "fields"}
ATTEMPTS = 4


class HookError(Exception):
    """A problem to show the user. Never put the webhook URL in one."""


def parse_url(raw: str) -> str:
    parts = urlsplit(raw.strip())
    match = re.fullmatch(r"(.*/webhooks/\d+/[^/]+)(?:/(?:slack|github|instatus|libredesk))?/?", parts.path)
    loopback = parts.hostname in ("localhost", "127.0.0.1", "::1")
    if parts.hostname and parts.hostname.endswith(("discord.com", "discordapp.com")):
        raise HookError(f"{VARIABLE} is a Discord webhook, create one in Fluxer and use its URL")
    if not match:
        raise HookError(f"{VARIABLE} does not look like a Fluxer webhook URL (…/webhooks/ID/TOKEN)")
    if parts.scheme != "https" and not (parts.scheme == "http" and loopback):
        raise HookError(f"{VARIABLE} must use https")
    return f"{parts.scheme}://{parts.netloc}{match.group(1)}"


def validate(body: dict) -> list[str]:
    """Problems Fluxer would reject, using the default instance limits."""
    problems: list[str] = []

    def text(where: str, value: object, high: int, low: int = 0) -> None:
        if value is None:
            return
        if not isinstance(value, str):
            problems.append(f"{where}: must be a string")
        elif not low <= len(value) <= high:
            problems.append(f"{where}: {len(value)} characters, allowed {low}-{high}")

    if not any(body.get(key) for key in ("content", "embeds", "attachments", "sticker_ids", "poll")):
        problems.append("nothing to post: add content, an embed, a file or a sticker")
    for key in body.keys() - KNOWN:
        reason = "Fluxer has no buttons, menus or other components yet" if key == "components" else "not a field Fluxer reads"
        problems.append(f"{key}: {reason}")
    text("content", body.get("content"), 4000)
    text("username", body.get("username"), 80, 1)
    text("thread_name", body.get("thread_name"), 100, 1)
    mentions = body.get("allowed_mentions") or {}
    if not isinstance(mentions, dict):
        problems.append("allowed_mentions: must be an object")
        mentions = {}
    if "parse" in mentions and ("users" in mentions or "roles" in mentions):
        problems.append("allowed_mentions: parse can't be sent together with users or roles")
    if len(body.get("sticker_ids") or []) > 3:
        problems.append("sticker_ids: at most 3")
    embeds = body.get("embeds") or []
    if not isinstance(embeds, list):
        return [*problems, "embeds: must be an array"]
    if len(embeds) > 10:
        problems.append(f"embeds: {len(embeds)}, the default limit is 10")
    for n, embed in enumerate(embeds):
        at = f"embeds[{n}]"
        if not isinstance(embed, dict):
            problems.append(f"{at}: must be an object")
            continue
        wrong = [key for key in ("author", "footer", "image", "thumbnail") if not isinstance(embed.get(key) or {}, dict)]
        fields = embed.get("fields") or []
        if not isinstance(fields, list) or not all(isinstance(field, dict) for field in fields):
            wrong.append("fields")
        if wrong:
            problems += [f"{at}.{key}: has the wrong type" for key in wrong]
            continue
        for key in embed.keys() - EMBED_KEYS:
            problems.append(f"{at}.{key}: not an embed field")
        text(f"{at}.title", embed.get("title"), 256)
        text(f"{at}.description", embed.get("description"), 4096, 1)
        text(f"{at}.url", embed.get("url"), 2048, 1)
        color = embed.get("color")
        if color is not None and (isinstance(color, bool) or not isinstance(color, int) or not 0 <= color <= 0xFFFFFF):
            problems.append(f"{at}.color: must be an integer from 0 to 16777215, such as 4604377 for #4641d9")
        text(f"{at}.author.name", (embed.get("author") or {}).get("name"), 256, 1)
        text(f"{at}.footer.text", (embed.get("footer") or {}).get("text"), 2048, 1)
        for key in ("image", "thumbnail"):
            text(f"{at}.{key}.url", (embed.get(key) or {}).get("url"), 2048, 1)
        if len(fields) > 25:
            problems.append(f"{at}.fields: {len(fields)}, at most 25")
        for m, field in enumerate(fields):
            text(f"{at}.fields[{m}].name", field.get("name", ""), 256, 1)
            text(f"{at}.fields[{m}].value", field.get("value", ""), 1024)
    return problems


def multipart(body: dict, files: list[Path]) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    body = {**body, "attachments": [{"id": n, "filename": file.name} for n, file in enumerate(files)]}
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n{json.dumps(body)}\r\n'.encode()]
    for n, file in enumerate(files):
        name = re.sub(r'["\r\n]', "_", file.name)
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="files[{n}]"; filename="{name}"\r\nContent-Type: {kind}\r\n\r\n'.encode() + file.read_bytes() + b"\r\n")
    return b"".join(parts) + f"--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


def explain(status: int, data: bytes) -> str:
    try:
        error = json.loads(data)
    except ValueError:
        return f"HTTP {status}"
    lines = [f"HTTP {status} {error.get('code', '')}: {error.get('message', '')}"]
    lines += [f"  {item.get('path')}: {item.get('code') or item.get('message')}" for item in error.get("errors") or []]
    return "\n".join(lines)


def call(method: str, url: str, body: bytes | None = None, content_type: str = "application/json") -> dict | None:
    headers = {"User-Agent": "devkit-for-fluxer", "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = content_type
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, method=method, headers=headers), timeout=30) as response:
                data = response.read()
                return json.loads(data) if data else None
        except urllib.error.HTTPError as error:
            data = error.read()
            if error.code == 429 or error.code >= 500:
                if attempt < ATTEMPTS:
                    try:
                        delay = float(json.loads(data)["retry_after"])
                    except (ValueError, KeyError, TypeError):
                        delay = float(error.headers.get("Retry-After") or 2**attempt)
                    time.sleep(min(delay, 60))
                    continue
            raise HookError(explain(error.code, data)) from None
        except (urllib.error.URLError, TimeoutError) as error:
            raise HookError(f"could not reach the instance: {getattr(error, 'reason', error)}") from None
    raise HookError("gave up after repeated errors")


def read_body(args: argparse.Namespace) -> dict:
    body: dict = {}
    if args.payload:
        source = sys.stdin.read() if args.payload == "-" else Path(args.payload).read_text(encoding="utf-8")
        body = json.loads(source)
        if not isinstance(body, dict):
            raise HookError("the payload must be a JSON object")
    for key in ("content", "username"):
        if getattr(args, key, None) is not None:
            body[key] = getattr(args, key)
    return body


def run(args: argparse.Namespace) -> str:
    if args.command == "delete":
        call("DELETE", f"{webhook()}/messages/{args.message_id}{thread(args)}")
        return f"deleted message {args.message_id}"
    body = read_body(args)
    files = [Path(name) for name in getattr(args, "file", None) or []]
    problems = [p for p in validate(body) if not (files and p.startswith("nothing to post"))]
    problems += [f"{file}: no such file" for file in files if not file.is_file()]
    if problems:
        raise HookError("\n".join(problems))
    if args.command == "check":
        return "ok"
    if args.command == "edit":
        call("PATCH", f"{webhook()}/messages/{args.message_id}{thread(args)}", json.dumps(body).encode())
        return f"edited message {args.message_id}"
    # The same nonce within five minutes returns the first message, so a retry can't post twice.
    body.setdefault("nonce", uuid.uuid4().hex)
    if args.dry_run:
        return json.dumps(body, indent=2, ensure_ascii=False)
    data, kind = multipart(body, files) if files else (json.dumps(body).encode(), "application/json")
    query = {"wait": "true", **({"thread_id": args.thread} if args.thread else {})}
    message = call("POST", f"{webhook()}?{urlencode(query)}", data, kind) or {}
    return f"sent message {message.get('id')} in channel {message.get('channel_id')}"


def webhook() -> str:
    raw = os.environ.get(VARIABLE)
    if not raw:
        raise HookError(f"set {VARIABLE} to the webhook URL")
    return parse_url(raw)


def thread(args: argparse.Namespace) -> str:
    return f"?{urlencode({'thread_id': args.thread})}" if args.thread else ""


def snowflake(value: str) -> str:
    if not value.isdigit():
        raise argparse.ArgumentTypeError("must be a numeric ID")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (("check", "validate a payload offline"), ("send", "post a message"), ("edit", "replace a message"), ("delete", "delete a message")):
        command = commands.add_parser(name, help=text)
        if name in ("edit", "delete"):
            command.add_argument("message_id", type=snowflake)
        if name != "delete":
            command.add_argument("payload", nargs="?", help="JSON file, or - for stdin")
            command.add_argument("--content")
        if name in ("check", "send"):
            command.add_argument("--username")
        if name != "check":
            command.add_argument("--thread", type=snowflake, metavar="THREAD_ID")
        if name == "send":
            command.add_argument("--file", action="append", metavar="PATH")
            command.add_argument("--dry-run", action="store_true", help="print the body and send nothing")
    try:
        print(run(parser.parse_args(argv)))
    except (HookError, OSError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
