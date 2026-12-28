#!/usr/bin/env python3
"""Build the public pages of a self-hosted Fluxer instance from facts about it.

    build_pages.py init site.json --from chat.example.com
    build_pages.py check site.json --live chat.example.com
    build_pages.py build site.json public

`--from` and `--live` read the instance's public /.well-known/fluxer document.
Nothing else uses the network. The pages are a starting point, not legal advice.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

ASSETS = Path(__file__).resolve().parent.parent / "assets"
PAGES = ("about", "terms", "privacy", "guidelines", "contact", "security")
REQUIRED = (
    "effective_date", "instance.name", "instance.url", "instance.about", "operator.name", "operator.country", "contact.support",
    "contact.privacy", "contact.abuse", "contact.legal", "contact.security", "law.governing", "hosting.provider", "hosting.country",
    "retention.server_log_days",
)
CHOICES = {
    "operator.kind": ("person", "organisation"), "law.region": ("eu", "uk", "us", "other"),
    "instance.signup": ("invite", "approval", "open"), "rules.adult_content": ("marked", "forbidden"),
}
PROMISES = (
    "answer data requests within a month, at contact.privacy",
    "tell people why you removed something or acted on their account, and look again when they ask",
    "have a person, not a script, decide on reports",
    "announce changes that matter at least 30 days ahead, and 30 days' notice if you close the instance",
    "delete server logs and backups after the number of days in site.json (Fluxer doesn't rotate your proxy's logs)",
    "read every contact address you list",
)
LIGHT_BG, DARK_BG = "#ffffff", "#15161b"


class PageError(Exception):
    """A problem to show the user without a traceback."""


def get(site: dict, path: str) -> object:
    value: object = site
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise PageError(f"site.json has no {path}")
        value = value[part]
    return value


# --- templates --------------------------------------------------------------

TAG = re.compile(r"\{\{(#if|#each|else|/if|/each|[a-z_.]+)(?:\s+([a-z_.]+)(?:\s*=\s*([a-z0-9_]+))?)?\}\}")


def expand(template: str, site: dict) -> tuple[str, list[str]]:
    """Fill a template. Values become \\x00n\\x00 marks, so they can't be read as Markdown or HTML."""
    values: list[str] = []

    def mark(value: object) -> str:
        values.append(str(value))
        return f"\x00{len(values) - 1}\x00"

    def block(position: int, active: bool, item: object, closing: str | None) -> tuple[str, int, str | None]:
        out: list[str] = []
        while True:
            tag = TAG.search(template, position)
            if tag is None:
                if closing:
                    raise PageError(f"template is missing {{{{{closing}}}}}")
                return "".join([*out, template[position:] if active else ""]), len(template), None
            if active:
                out.append(template[position : tag.start()])
            position = tag.end()
            name, path, wanted = tag.groups()
            if name in ("else", closing):
                return "".join(out), position, name
            if name == "#if":
                value = get(site, path)
                truth = str(value) == wanted if wanted else bool(value)
                text, position, end = block(position, active and truth, item, "/if")
                out.append(text)
                if end == "else":
                    text, position, _ = block(position, active and not truth, item, "/if")
                    out.append(text)
            elif name == "#each":
                start = position
                for entry in get(site, path) or [None]:
                    text, position, _ = block(start, active and entry is not None, entry, "/each")
                    out.append(text)
            elif active:
                out.append(mark(item if name == "this" else get(site, name)))

    return block(0, True, None, None)[0], values


def inline(text: str, values: list[str]) -> str:
    def link(match: re.Match) -> str:
        href = restore(match[2], values, escape=False)
        if not re.match(r"(https?://|mailto:|\.\./|#)", href):
            raise PageError(f"unsafe link target {href}")
        return f'<a href="{html.escape(href, quote=True)}">{match[1]}</a>'

    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return restore(text, values)


def restore(text: str, values: list[str], escape: bool = True) -> str:
    return re.sub(r"\x00(\d+)\x00", lambda m: html.escape(values[int(m[1])]) if escape else values[int(m[1])], text)


def markdown(text: str, values: list[str]) -> str:
    out = []
    for chunk in re.split(r"\n\s*\n", text.strip()):
        lines = [line for line in chunk.strip().splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0].startswith("## "):
            title = inline(lines[0][3:], values)
            slug = re.sub(r"[^a-z0-9]+", "-", html.unescape(title).lower()).strip("-")
            out.append(f'<h2 id="{slug}">{title}</h2>')
            lines = lines[1:]
        if not lines:
            continue
        if lines[0].startswith("|"):
            rows = [[inline(cell.strip(), values) for cell in line.strip().strip("|").split("|")] for line in lines]
            head = "".join(f'<th scope="col">{cell}</th>' for cell in rows[0])
            body = "".join("<tr>" + f'<th scope="row">{row[0]}</th>' + "".join(f"<td>{c}</td>" for c in row[1:]) + "</tr>" for row in rows[2:])
            out.append(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
        elif all(line.startswith("- ") for line in lines):
            out.append("<ul>" + "".join(f"<li>{inline(line[2:], values)}</li>" for line in lines) + "</ul>")
        elif lines[-1].startswith("- "):
            first = next(n for n, line in enumerate(lines) if line.startswith("- "))
            out.append(f"<p>{inline(' '.join(lines[:first]), values)}</p>")
            out.append("<ul>" + "".join(f"<li>{inline(line[2:], values)}</li>" for line in lines[first:]) + "</ul>")
        else:
            out.append(f"<p>{inline(' '.join(lines), values)}</p>")
    return "\n".join(out)


# --- look -------------------------------------------------------------------

def contrast(a: str, b: str) -> float:
    def light(color: str) -> float:
        parts = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, blue = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * blue
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable(color: str, background: str) -> str:
    """The accent, moved towards black or white until text in it passes 4.5:1."""
    target = 0 if contrast("#000000", background) > contrast("#ffffff", background) else 255
    for step in range(21):
        mixed = "#" + "".join(f"{round(int(color[i:i + 2], 16) + (target - int(color[i:i + 2], 16)) * step / 20):02x}" for i in (1, 3, 5))
        if contrast(mixed, background) >= 4.5:
            return mixed
    return "#000000" if target == 0 else "#ffffff"


CSS = """
:root{color-scheme:light dark;--bg:%s;--text:#1c1d22;--soft:#5b5e6b;--line:#d9dbe3;--accent:%s;--warn:#8a5a00}
@media(prefers-color-scheme:dark){:root{--bg:%s;--text:#eceef4;--soft:#a5a9b8;--line:#33353f;--accent:%s;--warn:#e5b454}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:1.0625rem/1.6 system-ui,sans-serif}
.wrap{max-width:43rem;margin:0 auto;padding:0 1.25rem}
header{padding:1.5rem 0;display:flex;flex-wrap:wrap;gap:.5rem 1.5rem;justify-content:space-between}
header a:first-child{font-weight:700;font-size:1.125rem;color:inherit;text-decoration:none}
a{color:var(--accent);overflow-wrap:anywhere}a:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
h1{font-size:clamp(2rem,7vw,3rem);line-height:1.1;letter-spacing:-.02em;margin:2rem 0 .75rem;text-wrap:balance}
h2{font-size:1.375rem;line-height:1.3;margin:2.75rem 0 .5rem;scroll-margin-top:1rem}
p,ul{margin:.75rem 0}ul{padding-left:1.25rem}li+li{margin-top:.35rem}
.lead{font-size:1.1875rem;color:var(--soft)}.soft{color:var(--soft);font-size:.9375rem}
.draft{border:2px solid var(--warn);padding:.75rem 1rem;margin:1.5rem 0}
table{width:100%%;border-collapse:collapse;margin:1rem 0}th,td{text-align:left;vertical-align:top;padding:.65rem .75rem .65rem 0;border-top:1px solid var(--line);overflow-wrap:anywhere}
thead th{border-top:0;color:var(--soft);font-size:.9375rem;font-weight:600}tbody th{font-weight:600;width:42%%}
@media(max-width:34rem){thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%%)}tr,tbody th,td{display:block;width:auto}tr{border-top:1px solid var(--line);padding:.75rem 0}tbody th,td{border:0;padding:0}}
footer{border-top:1px solid var(--line);margin-top:4rem;padding:1.5rem 0 3rem;display:flex;flex-wrap:wrap;gap:.5rem 1.5rem}
@media print{header,footer,.draft{display:none}}
"""
NAMES = {"about": "About", "terms": "Terms", "privacy": "Privacy", "guidelines": "Guidelines", "contact": "Contact", "security": "Security"}


def layout(site: dict, title: str, summary: str, body: str, dated: bool, up: str = "../") -> str:
    accent = str(site.get("theme_color") or "#4641d9")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        raise PageError("theme_color must look like #4641d9")
    css = CSS % (LIGHT_BG, readable(accent, LIGHT_BG), DARK_BG, readable(accent, DARK_BG))
    name, url = html.escape(site["instance"]["name"]), html.escape(site["instance"]["url"], quote=True)
    day = date.fromisoformat(site["effective_date"])
    stamp = f'<p class="soft">In effect from <time datetime="{day}">{day.day} {day:%B %Y}</time></p>' if dated else ""
    draft = "" if site.get("reviewed") else '<p class="draft"><strong>Draft.</strong> Nobody has reviewed this page yet, so it doesn\'t apply.</p>'
    links = "".join(f'<a href="{up}{page}/">{label}</a>' for page, label in NAMES.items())
    return (
        f'<!doctype html>\n<html lang="{html.escape(site.get("language") or "en", quote=True)}">\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>{title}{"" if name in title else " | " + name}</title>\n'
        f'<meta name="description" content="{summary}">\n<style>{css}</style>\n</head>\n<body>\n<div class="wrap">\n'
        f'<header><a href="{up}about/">{name}</a><a href="{url}">Open the chat</a></header>\n<main>\n'
        f'<h1>{title}</h1>\n<p class="lead">{summary}</p>\n{stamp}{draft}\n{body}\n</main>\n<footer>{links}</footer>\n</div>\n</body>\n</html>\n'
    )


# --- checks -----------------------------------------------------------------

def missing(site: dict) -> list[str]:
    problems = [f"{path} is empty" for path in REQUIRED if get(site, path) in ("", None)]
    for path, allowed in CHOICES.items():
        if get(site, path) not in allowed:
            problems.append(f"{path} must be one of {', '.join(allowed)}")
    if urlsplit(str(get(site, "instance.url"))).scheme != "https":
        problems.append("instance.url must start with https://")
    try:
        date.fromisoformat(str(site["effective_date"]))
    except ValueError:
        problems.append("effective_date must look like 2027-01-31")
    if get(site, "law.region") in ("eu", "uk") and not get(site, "law.authority_name"):
        problems.append("law.authority_name is empty, people must be told where they can complain")
    hosting = site["hosting"]
    if hosting["backup_provider"] and not hosting["backup_days"]:
        problems.append("hosting.backup_days is empty although there is a backup provider")
    for kind in ("uploads", "backup"):
        if hosting[f"{kind}_provider"] and not hosting[f"{kind}_country"]:
            problems.append(f"hosting.{kind}_country is empty")
    return problems


def warnings(site: dict) -> list[str]:
    notes = []
    age, region = get(site, "rules.minimum_age"), get(site, "law.region")
    if not isinstance(age, int) or age < 13:
        notes.append("rules.minimum_age is under 13, which is Fluxer's own lowest age and the US children's privacy (COPPA) line")
    elif region == "eu" and age < 16:
        notes.append("rules.minimum_age is under 16: some EU countries need a parent's consent up to 16, check yours")
    if not get(site, "operator.address"):
        notes.append("operator.address is empty: EU and UK law usually asks for a postal address when a service isn't purely private")
    if get(site, "instance.name").strip().lower() == "fluxer":  # type: ignore[union-attr]
        notes.append("instance.name is Fluxer: the trademark policy asks for your own instance name")
    if not get(site, "retention.session_ip_days"):
        notes.append("retention.session_ip_days is 0: IP addresses stay as long as a session does. FLUXER_SESSION_IP_RETENTION_DAYS=30 clears them sooner")
    if not get(site, "hosting.backup_days"):
        notes.append("hosting.backup_days is empty, so the policy says you keep no backups")
    if get(site, "software.modified") and "fluxerapp/fluxer" in str(get(site, "software.source_url")):
        notes.append("software.modified is true but source_url is upstream: the AGPL asks you to offer your changed source")
    if not get(site, "features.email_provider"):
        notes.append("features.email_provider is empty, so the policy names no email service")
    return notes


def facts(document: dict) -> dict[str, object]:
    """site.json values that an instance's discovery document can tell us."""
    public, features, services = document.get("app_public") or {}, document.get("features") or {}, document.get("services") or {}
    branding, push = public.get("branding") or {}, document.get("push") or {}
    found: dict[str, object] = {
        "instance.name": branding.get("product_name"),
        "instance.status_url": branding.get("status_page_url"),
        "instance.signup": {"open": "open", "approval": "approval"}.get((document.get("registration") or {}).get("mode", ""), None),
        "features.voice": features.get("voice_enabled"),
        "features.date_of_birth": features.get("date_of_birth_step"),
        "features.gif_search": services.get("gif_enabled"),
        "features.youtube_previews": services.get("youtube_enabled"),
        "features.bluesky": services.get("bluesky_enabled"),
        "features.payments": features.get("stripe_enabled"),
    }
    if push.get("external_relay_url"):
        found["features.push_relay"] = urlsplit(push["external_relay_url"]).hostname == "push.fluxer.com"
    if features.get("account_deletion_grace_period_hours"):
        hours = features["account_deletion_grace_period_hours"]
        found["retention.deletion_grace_days"] = -(-hours // 24)
    return {path: value for path, value in found.items() if value is not None}


def prefill(site: dict, document: dict, url: str) -> dict:
    site["instance"]["url"] = url
    for path, value in facts(document).items():
        section, key = path.split(".")
        site[section][key] = value
    color = ((document.get("app_public") or {}).get("branding") or {}).get("theme_color")
    if color and re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        site["theme_color"] = color
    return site


def compare(site: dict, document: dict) -> list[str]:
    notes = [f"{path} is {get(site, path)!r}, the instance says {value!r}" for path, value in facts(document).items() if get(site, path) != value]
    if (document.get("features") or {}).get("emails_enabled") and not get(site, "features.email_provider"):
        notes.append("features.email_provider is empty, but the instance sends email")
    if (document.get("sso") or {}).get("enabled") and not get(site, "features.sso_provider"):
        notes.append("features.sso_provider is empty, but single sign-on is on")
    legal = (document.get("app_public") or {}).get("legal") or {}
    notes += [f"the instance has no {key} set yet" for key in ("terms_url", "privacy_url", "guidelines_url") if not legal.get(key)]
    return notes


def fetch(address: str) -> tuple[str, dict]:
    parts = urlsplit(address if "://" in address else "https://" + address)
    if parts.scheme != "https" or not parts.hostname or parts.username:
        raise PageError("use the https address of the instance")
    base = f"https://{parts.netloc}"
    request = urllib.request.Request(base + "/.well-known/fluxer", headers={"Accept": "application/json", "User-Agent": "devkit-for-fluxer"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return base, json.loads(response.read(5_000_000))
    except (OSError, ValueError) as error:
        raise PageError(f"could not read {base}/.well-known/fluxer: {error}") from error


# --- output -----------------------------------------------------------------

def build(site: dict, out: Path) -> list[str]:
    problems = missing(site)
    if problems:
        raise PageError("fill these in first:\n  " + "\n  ".join(problems))
    for page in PAGES:
        source = (ASSETS / "templates" / f"{page}.md").read_text(encoding="utf-8")
        text, values = expand(source, site)
        head, _, body = text.partition("\n\n")
        meta = dict(line.split(": ", 1) for line in head.splitlines())
        title, summary = (html.escape(restore(meta[key], values, escape=False), quote=True) for key in ("title", "summary"))
        dated = page in ("terms", "privacy", "guidelines")
        target = out / page / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(layout(site, title, summary, markdown(body, values), dated), encoding="utf-8")
    (out / "index.html").write_text('<!doctype html>\n<meta charset="utf-8">\n<title>About</title>\n<meta http-equiv="refresh" content="0;url=about/">\n<p><a href="about/">About this instance</a></p>\n', encoding="utf-8")
    expires = (datetime.now(timezone.utc) + timedelta(days=330)).strftime("%Y-%m-%dT00:00:00Z")
    known = out / ".well-known"
    known.mkdir(exist_ok=True)
    (known / "security.txt").write_text(f"Contact: mailto:{site['contact']['security']}\nExpires: {expires}\nPreferred-Languages: {site.get('language') or 'en'}\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return [*PAGES]


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise PageError(f"no {path}, run init first") from error
    except ValueError as error:
        raise PageError(f"{path} is not valid JSON: {error}") from error


def run(args: argparse.Namespace) -> int:
    if args.command == "init":
        if args.site.exists():
            raise PageError(f"{args.site} exists already")
        site = load(ASSETS / "site.example.json")
        if args.source:
            base, document = fetch(args.source)
            site = prefill(site, document, base)
        args.site.write_text(json.dumps(site, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.site}. Still needed:\n  " + "\n  ".join(missing(site)))
        return 0
    site = load(args.site)
    if args.command == "build":
        done = build(site, args.out)
        print(f"wrote {', '.join(done)} to {args.out}" + ("" if site.get("reviewed") else ", marked as drafts until reviewed is true"))
        return 0
    problems = missing(site)
    groups = [("Missing", problems), ("Check", warnings(site)), ("Differs from the instance", compare(site, fetch(args.live)[1]) if args.live else []), ("These pages promise that you will", list(PROMISES))]
    for title, lines in groups:
        if lines:
            print(f"{title}:\n  - " + "\n  - ".join(lines))
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="write a starter site.json")
    init.add_argument("site", type=Path)
    init.add_argument("--from", dest="source", metavar="HOST", help="prefill from this instance")
    check = commands.add_parser("check", help="list missing facts, risks and promises")
    check.add_argument("site", type=Path)
    check.add_argument("--live", metavar="HOST", help="compare with this instance")
    make = commands.add_parser("build", help="write the pages")
    make.add_argument("site", type=Path)
    make.add_argument("out", type=Path)
    try:
        return run(parser.parse_args(argv))
    except (PageError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
