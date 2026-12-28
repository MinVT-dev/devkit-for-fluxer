#!/usr/bin/env python3
"""Static status page for a self-hosted Fluxer instance, in the format Fluxer's apps read.

    status_page.py init status --name "My Chat" --url https://status.example.com --instance https://chat.example.com
    status_page.py check status
    status_page.py incident open status --title "Uploads fail" --impact minor --message "Looking into it."
    status_page.py incident update status ID --state resolved --message "Fixed."
    status_page.py maintenance status --title "Upgrade" --start 2027-01-05T20:00Z --end 2027-01-05T21:00Z --message "Short restart."
    status_page.py verify https://status.example.com

`check` only contacts the addresses in config.json. `verify` only contacts the page you name.
"""
from __future__ import annotations

import argparse
import base64
import html
import http.client
import json
import os
import re
import shutil
import ssl
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

IMPACTS = {"minor": "degraded_performance", "major": "partial_outage", "critical": "major_outage"}
STATES = ("investigating", "identified", "monitoring", "resolved")
SEVERITY = ["operational", "under_maintenance", "degraded_performance", "partial_outage", "major_outage"]
LABELS = {
    "operational": "Working", "under_maintenance": "Maintenance", "degraded_performance": "Problems",
    "partial_outage": "Partly down", "major_outage": "Down",
}
INDICATOR = {"operational": "none", "under_maintenance": "maintenance", "degraded_performance": "minor", "partial_outage": "major", "major_outage": "critical"}
DAYS = 90
LIGHT_BG, DARK_BG = "#ffffff", "#15161b"


class StatusError(Exception):
    """A problem to show the user without a traceback."""


# --- files and time ---------------------------------------------------------

def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text: str) -> datetime:
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as error:
        raise StatusError(f"{text} is not a time, use 2027-01-05T20:00Z") from error
    if moment.tzinfo is None:
        raise StatusError(f"{text} has no time zone, end it with Z for UTC")
    return moment.astimezone(timezone.utc)


def read_json(path: Path, default: object) -> object:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise StatusError(f"{path} is not valid JSON: {error}") from error


def write(path: Path, text: str) -> None:
    """Replace a file in one step, so a visitor never gets half a page."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def load_config(folder: Path) -> dict:
    config = read_json(folder / "config.json", None)
    if not isinstance(config, dict):
        raise StatusError(f"no config.json in {folder}, run init first")
    for key in ("name", "url", "instance", "components"):
        if not config.get(key):
            raise StatusError(f"config.json needs {key}")
    for key in ("url", "instance"):
        if urlsplit(config[key]).scheme != "https":
            raise StatusError(f"config.json {key} must start with https://")
        if config[key].endswith("/"):
            raise StatusError(f"remove the trailing slash from {key}: Fluxer adds /api/summary.json to the address as it is")
    ids = [component["id"] for component in config["components"]]
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r"[a-z0-9-]+", i) for i in ids):
        raise StatusError("component ids must be unique and use a-z, 0-9 and -")
    return config


def load_events(folder: Path) -> list[dict]:
    return read_json(folder / "events.json", [])  # type: ignore[return-value]


def save_events(folder: Path, events: list[dict]) -> None:
    write(folder / "events.json", json.dumps(events, indent=2, ensure_ascii=False) + "\n")


# --- incidents and maintenance ----------------------------------------------

def new_id(title: str, now: datetime, taken: set[str]) -> str:
    base = f"{now:%Y-%m-%d}-" + (re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-") or "event")
    candidate, n = base, 2
    while candidate in taken:
        candidate, n = f"{base}-{n}", n + 1
    return candidate


def check_components(folder: Path, components: list[str]) -> None:
    known = [component["id"] for component in load_config(folder)["components"]]
    for component in components:
        if component not in known:
            raise StatusError(f"no component {component}, config.json has {', '.join(known)}")


def open_incident(folder: Path, title: str, impact: str, message: str, components: list[str], now: datetime) -> dict:
    if impact not in IMPACTS:
        raise StatusError(f"impact is one of {', '.join(IMPACTS)}")
    check_components(folder, components)
    events = load_events(folder)
    event = {
        "id": new_id(title, now, {e["id"] for e in events}), "name": title, "type": "incident", "status": "investigating", "impact": impact,
        "components": components, "starts_at": iso(now), "ends_at": None, "updates": [{"posted_at": iso(now), "status": "investigating", "body": message}],
    }
    save_events(folder, [event, *events])
    return event


def update_incident(folder: Path, event_id: str, state: str, message: str, now: datetime, state_from: str | None = None) -> dict:
    if state not in STATES:
        raise StatusError(f"state is one of {', '.join(STATES)}")
    events = load_events(folder)
    automatic: list[dict] = []
    event = next((e for e in events if e["id"] == event_id and e["type"] == "incident"), None)
    if event is None:
        # An automatic incident moves to events.json, and from then on what a person wrote wins.
        automatic = load_state(folder, state_from)["events"]
        event = next((e for e in automatic if e["id"] == event_id), None)
        if event:
            events.insert(0, event)
    if event is None:
        open_ids = [e["id"] for e in events + automatic if e["type"] == "incident" and e["status"] != "resolved"]
        raise StatusError(f"no incident {event_id}, open ones: {', '.join(open_ids) or 'none'}")
    event["status"] = state
    event["ends_at"] = iso(now) if state == "resolved" else None
    event["updates"].insert(0, {"posted_at": iso(now), "status": state, "body": message})
    save_events(folder, events)
    return event


def plan_maintenance(folder: Path, title: str, start: datetime, end: datetime, message: str, components: list[str], now: datetime) -> dict:
    if end - start < timedelta(minutes=1):
        raise StatusError("maintenance must end at least a minute after it starts, or Fluxer ignores it")
    check_components(folder, components)
    events = load_events(folder)
    event = {
        "id": new_id(title, start, {e["id"] for e in events}), "name": title, "type": "maintenance", "status": "scheduled", "impact": None,
        "components": components, "starts_at": iso(start), "ends_at": iso(end), "updates": [{"posted_at": iso(now), "status": "scheduled", "body": message}],
    }
    save_events(folder, [event, *events])
    return event


def with_clock(event: dict, now: datetime) -> dict:
    if event["type"] != "maintenance":
        return event
    state = "scheduled" if now < parse_time(event["starts_at"]) else "in_progress" if now < parse_time(event["ends_at"]) else "completed"
    return {**event, "status": state}


# --- checks -----------------------------------------------------------------

def probe(check: dict) -> str | None:
    """None when the check passes, otherwise a short reason."""
    timeout = check.get("timeout", 10)
    if check.get("type", "http") == "websocket":
        parts = urlsplit(check["url"])
        secure = parts.scheme == "wss"
        maker = http.client.HTTPSConnection if secure else http.client.HTTPConnection
        options = {"context": ssl.create_default_context()} if secure else {}
        connection = maker(parts.netloc, timeout=timeout, **options)
        query = "&".join(part for part in (parts.query, "v=1&encoding=json") if part)
        try:
            connection.request("GET", f"{parts.path or '/'}?{query}", headers={
                "Connection": "Upgrade", "Upgrade": "websocket", "Sec-WebSocket-Version": "13",
                "Sec-WebSocket-Key": base64.b64encode(os.urandom(16)).decode(),
            })
            code = connection.getresponse().status
            return None if code == 101 else f"answered {code} instead of opening a WebSocket"
        except (OSError, http.client.HTTPException) as error:
            return type(error).__name__
        finally:
            connection.close()
    request = urllib.request.Request(check["url"], headers={"User-Agent": "devkit-for-fluxer-status"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(65536).decode("utf-8", "replace")
        expected = check.get("expect")
        return None if not expected or expected in body else "answered without the expected text"
    except urllib.error.HTTPError as error:
        return f"answered {error.code}"
    except (OSError, http.client.HTTPException) as error:
        return type(getattr(error, "reason", error)).__name__


def clean_state(raw: object) -> dict:
    """Accept a state file only in the shape this script writes."""
    state: dict = {"checked_at": None, "components": {}, "events": []}
    if not isinstance(raw, dict):
        return state
    components = raw.get("components")
    for name, item in (components.items() if isinstance(components, dict) else ()):
        if not isinstance(item, dict):
            continue
        days = {d: [int(v[0]), int(v[1])] for d, v in (item.get("days") or {}).items() if re.fullmatch(r"\d{4}-\d\d-\d\d", d)}
        state["components"][str(name)] = {"fails": int(item.get("fails") or 0), "ok": bool(item.get("ok")), "days": days}
    state["checked_at"] = raw.get("checked_at") if isinstance(raw.get("checked_at"), str) else None
    needed = {"id", "name", "type", "status", "impact", "components", "starts_at", "ends_at", "updates"}
    state["events"] = [e for e in raw.get("events") or [] if isinstance(e, dict) and needed <= e.keys() and re.fullmatch(r"[a-z0-9-]+", str(e["id"]))]
    return state


def load_state(folder: Path, source: str | None = None) -> dict:
    if source:
        parts = urlsplit(source)
        if parts.scheme != "https":
            raise StatusError("--state-from must be an https address")
        try:
            with urllib.request.urlopen(f"{source}?t={int(datetime.now().timestamp())}", timeout=20) as response:
                return clean_state(json.loads(response.read(5_000_000)))
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return clean_state(None)
            raise StatusError(f"could not read {source}: {error}") from error
        except (OSError, ValueError) as error:
            raise StatusError(f"could not read {source}: {error}") from error
    return clean_state(read_json(folder / "public" / "api" / "state.json", None))


def check_site(folder: Path, now: datetime | None = None, state_from: str | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    config, state = load_config(folder), load_state(folder, state_from)
    threshold = max(1, int(config.get("fail_after", 2)))
    today = f"{now:%Y-%m-%d}"
    oldest = f"{now - timedelta(days=DAYS - 1):%Y-%m-%d}"
    results = {}
    for component in config["components"]:
        if "check" not in component:
            continue
        reason = probe(component["check"])
        item = state["components"].setdefault(component["id"], {"fails": 0, "ok": True, "days": {}})
        good, total = item["days"].get(today, [0, 0])
        item["days"] = {day: value for day, value in item["days"].items() if day >= oldest}
        item["days"][today] = [good + (reason is None), total + 1]
        item["fails"] = 0 if reason is None else item["fails"] + 1
        item["ok"] = item["fails"] < threshold
        results[component["id"]] = reason
        current = next((e for e in state["events"] if e["components"] == [component["id"]] and e["status"] != "resolved"), None)
        if item["fails"] >= threshold and current is None:
            title = f"{component['name']} is not responding"
            taken = {e["id"] for e in state["events"] + load_events(folder)}
            state["events"].insert(0, {
                "id": new_id("auto " + title, now, taken), "name": title, "type": "incident", "status": "investigating",
                "impact": component.get("impact", "major"), "components": [component["id"]], "starts_at": iso(now), "ends_at": None,
                "updates": [{"posted_at": iso(now), "status": "investigating", "body": f"Our automatic check failed {item['fails']} times in a row."}],
            })
        elif reason is None and current is not None:
            current.update(status="resolved", ends_at=iso(now))
            current["updates"].insert(0, {"posted_at": iso(now), "status": "resolved", "body": "Our automatic check passes again."})
    for event in state["events"]:
        if event["status"] != "resolved" and not set(event["components"]) & results.keys():
            event.update(status="resolved", ends_at=iso(now))
            event["updates"].insert(0, {"posted_at": iso(now), "status": "resolved", "body": "We no longer check this service."})
    state["checked_at"] = iso(now)
    state["events"] = [e for e in state["events"] if e["status"] != "resolved" or e["starts_at"][:10] >= oldest]
    build_site(folder, now, state)
    return results


# --- output -----------------------------------------------------------------

def assemble(config: dict, state: dict, manual: list[dict], now: datetime) -> tuple[dict, list[dict]]:
    written = {e["id"] for e in manual}
    automatic = [e for e in state["events"] if e["id"] not in written]
    events = sorted((with_clock(e, now) for e in [*manual, *automatic]), key=lambda e: e["starts_at"], reverse=True)
    active = [e for e in events if e["status"] not in ("resolved", "completed", "scheduled")]
    components = []
    for component in config["components"]:
        level = "operational"
        for event in active:
            if component["id"] in event["components"]:
                found = "under_maintenance" if event["type"] == "maintenance" else IMPACTS[event["impact"]]
                level = max(level, found, key=SEVERITY.index)
        components.append({"id": component["id"], "name": component["name"], "description": component.get("description", ""), "status": level})
    levels = [c["status"] for c in components] + ["under_maintenance" if e["type"] == "maintenance" else IMPACTS[e["impact"]] for e in active]
    worst = max(levels, key=SEVERITY.index)
    public = []
    for event in events:
        if event["status"] in ("resolved", "completed") and event["starts_at"] < iso(now - timedelta(days=14)):
            continue
        public.append({**event, "url": f"{config['url']}/incidents/{event['id']}/"})
    summary = {"status": {"indicator": INDICATOR[worst], "description": headline(components, active)}, "components": components, "events": public}
    return summary, events


def headline(components: list[dict], active: list[dict]) -> str:
    if not active:
        return "Everything is working"
    incidents = [e for e in active if e["type"] == "incident"]
    if not incidents:
        return active[0]["name"]
    return incidents[0]["name"] if len(incidents) == 1 else f"{len(incidents)} open problems"


def channels(color: str) -> list[int]:
    return [int(color[i : i + 2], 16) for i in (1, 3, 5)]


def contrast(a: str, b: str) -> float:
    def light(color: str) -> float:
        parts = [c / 255 for c in channels(color)]
        r, g, b_ = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable(color: str, background: str) -> str:
    """The accent, moved towards black or white until text in it passes 4.5:1."""
    target = 0 if contrast("#000000", background) > contrast("#ffffff", background) else 255
    for step in range(0, 21):
        mixed = "#" + "".join(f"{round(c + (target - c) * step / 20):02x}" for c in channels(color))
        if contrast(mixed, background) >= 4.5:
            return mixed
    return "#000000" if target == 0 else "#ffffff"


CSS = """
:root{color-scheme:light dark;--bg:%(light)s;--text:#1c1d22;--soft:#5b5e6b;--line:#d9dbe3;--accent:%(accent_light)s;--good:#1a7f4b;--warn:#8a5a00;--bad:#b3261e;--none:#d9dbe3}
@media(prefers-color-scheme:dark){:root{--bg:%(dark)s;--text:#eceef4;--soft:#a5a9b8;--line:#33353f;--accent:%(accent_dark)s;--good:#4cc38a;--warn:#e5b454;--bad:#ff8a80;--none:#33353f}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:1.0625rem/1.55 system-ui,sans-serif}
.wrap{max-width:46rem;margin:0 auto;padding:0 1.25rem}
header{padding:1.5rem 0;display:flex;flex-wrap:wrap;gap:.5rem 1.5rem;justify-content:space-between}
header strong{font-size:1.125rem}
a{color:var(--accent)}a:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
h1{font-size:clamp(2rem,7vw,3.25rem);line-height:1.08;letter-spacing:-.02em;margin:2.5rem 0 .75rem;text-wrap:balance;overflow-wrap:anywhere}
h2{font-size:1.25rem;margin:3rem 0 .5rem}h3{font-size:1.0625rem;margin:0;overflow-wrap:anywhere}
.soft{color:var(--soft);margin:0}.stale{border:2px solid var(--warn);padding:.75rem 1rem;margin:1rem 0}
.good{color:var(--good)}.warn{color:var(--warn)}.bad{color:var(--bad)}
.event{border-top:1px solid var(--line);padding:1.25rem 0}.now{margin-top:1.5rem}.event p{margin:.35rem 0;overflow-wrap:anywhere}.event ol{list-style:none;margin:.75rem 0 0;padding:0}.event li+li{margin-top:.75rem}
.row{border-top:1px solid var(--line);padding:1rem 0;display:grid;grid-template-columns:1fr auto;gap:.25rem 1rem}.row .soft{grid-column:1/-1;font-size:.9375rem}
.strip{grid-column:1/-1;display:flex;gap:2px;height:1.5rem;margin-top:.35rem}.strip i{flex:1;min-width:1px;background:var(--none)}.strip .ok{background:var(--good)}.strip .mid{background:var(--warn)}.strip .no{background:var(--bad)}
footer{border-top:1px solid var(--line);margin-top:4rem;padding:1.5rem 0 3rem;display:flex;flex-wrap:wrap;gap:.5rem 1.5rem}
"""
TONE = {"operational": "good", "under_maintenance": "warn", "degraded_performance": "warn", "partial_outage": "bad", "major_outage": "bad"}
SCRIPT = """
const checked=document.querySelector('[data-checked]');
if(checked){const minutes=Math.round((Date.now()-Date.parse(checked.dataset.checked))/6e4);
if(minutes>30){const note=document.querySelector('.stale');note.hidden=false;note.querySelector('span').textContent=minutes<120?minutes+' minutes':Math.round(minutes/60)+' hours'}}
"""


def e(value: object) -> str:
    return html.escape(str(value), quote=True)


def when(text: str) -> str:
    moment = parse_time(text)
    return f'<time datetime="{e(text)}">{moment.day} {moment:%B %Y, %H:%M} UTC</time>'


def layout(config: dict, title: str, body: str, home: str) -> str:
    accent = config.get("theme_color", "#4641d9")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        raise StatusError("theme_color must look like #4641d9")
    css = CSS % {"light": LIGHT_BG, "dark": DARK_BG, "accent_light": readable(accent, LIGHT_BG), "accent_dark": readable(accent, DARK_BG)}
    links = [("Open " + config["name"], config["instance"]), *[(link["label"], link["url"]) for link in config.get("links", [])], ("Status as JSON", f"{home}api/summary.json")]
    footer = "".join(f'<a href="{e(url)}">{e(label)}</a>' for label, url in links)
    return (
        f'<!doctype html>\n<html lang="{e(config.get("language", "en"))}">\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>{e(title)}</title>\n'
        f'<meta name="description" content="Current status of {e(config["name"])}">\n<style>{css}</style>\n</head>\n<body>\n<div class="wrap">\n'
        f'<header><strong>{e(config["name"])} status</strong><a href="{e(config["instance"])}">Go to the chat</a></header>\n'
        f"<main>\n{body}\n</main>\n<footer>{footer}</footer>\n</div>\n</body>\n</html>\n"
    )


def until(start: str, end: str) -> str:
    """The end of a period, without repeating the date when it's the same day."""
    moment = parse_time(end)
    return when(end) if start[:10] != end[:10] else f'<time datetime="{e(end)}">{moment:%H:%M} UTC</time>'


def show_event(event: dict, home: str, full: bool, names: dict[str, str], titled: bool = True) -> str:
    """One event. `full` is its own page. Without `titled` the page's headline already names it."""
    link = f'{home}incidents/{e(event["id"])}/'
    title = "" if full or not titled else f'<h3><a href="{link}">{e(event["name"])}</a></h3>'
    affected = ", ".join(names.get(c, c) for c in event["components"])
    span = when(event["starts_at"]) + (f" to {until(event['starts_at'], event['ends_at'])}" if event["ends_at"] else "")
    updates = event["updates"] if full else event["updates"][:1]
    items = "".join(f"<li><strong>{e(u['status'].replace('_', ' ').capitalize())}</strong> {when(u['posted_at'])}<p>{e(u['body'])}</p></li>" for u in updates)
    state = "" if event["type"] == "incident" else f" ({e(event['status'].replace('_', ' '))})"
    return (
        f'<article class="event">{title}<p class="soft">{"Maintenance" + state if event["type"] == "maintenance" else "Incident"}, {span}'
        f'{". Affects " + e(affected) if affected else ""}</p><ol>{items}</ol>{"" if full or titled else f"""<p><a href="{link}">All updates</a></p>"""}</article>'
    )


def strip(days: dict[str, list[int]], now: datetime) -> tuple[str, str]:
    good = sum(v[0] for v in days.values())
    total = sum(v[1] for v in days.values())
    cells = []
    for back in range(DAYS - 1, -1, -1):
        value = days.get(f"{now - timedelta(days=back):%Y-%m-%d}")
        share = value[0] / value[1] if value and value[1] else None
        cells.append("<i></i>" if share is None else f'<i class="{"ok" if share >= 0.995 else "mid" if share >= 0.9 else "no"}"></i>')
    # Round down: 99.996 must not read as 100 per cent.
    percent = int(good / total * 10000) / 100
    first = parse_time(min(days) + "T00:00Z")
    label = f"{percent:g}% of checks passed since {first.day} {first:%B %Y}"
    return f'<div class="strip" role="img" aria-label="{label}, one bar for each of the last {DAYS} days">{"".join(cells)}</div>', label


def build_site(folder: Path, now: datetime | None = None, state: dict | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    config = load_config(folder)
    state = state if state is not None else load_state(folder)
    summary, events = assemble(config, state, load_events(folder), now)
    names = {c["id"]: c["name"] for c in config["components"]}
    active = [ev for ev in events if ev["status"] not in ("resolved", "completed", "scheduled")]
    planned = [ev for ev in events if ev["status"] == "scheduled"]
    past = [ev for ev in events if ev["status"] in ("resolved", "completed")]
    parts = [f"<h1>{e(summary['status']['description'])}</h1>"]
    if state["checked_at"]:
        parts.append(f'<p class="soft" data-checked="{e(state["checked_at"])}">Last checked {when(state["checked_at"])}</p>')
        parts.append('<p class="stale" hidden>The last check was <span></span> ago, so this page may be out of date.</p>')
    else:
        parts.append('<p class="soft">Updated by hand. No automatic checks have run yet.</p>')
    same = len(active) == 1 and active[0]["name"] == summary["status"]["description"]
    if active:
        parts.append('<div class="now">' + "".join(show_event(ev, "", False, names, titled=not same) for ev in active) + "</div>")
    if planned:
        parts.append("<h2>Planned maintenance</h2>" + "".join(show_event(ev, "", False, names) for ev in reversed(planned)))
    parts.append("<h2>Services</h2>")
    for component in summary["components"]:
        days = state["components"].get(component["id"], {}).get("days")
        bars, label = strip(days, now) if days else ("", "")
        about = ". ".join(text for text in (component["description"].rstrip("."), label) if text) + "."
        parts.append(
            f'<div class="row"><h3>{e(component["name"])}</h3><strong class="{TONE[component["status"]]}">{LABELS[component["status"]]}</strong>'
            f'{f"""<p class="soft">{e(about)}</p>""" if about != "." else ""}{bars}</div>'
        )
    parts.append("<h2>Past incidents</h2>")
    parts.append("".join(show_event(ev, "", False, names) for ev in past[:10]) or f'<p class="soft">None in the last {DAYS} days.</p>')
    if len(past) > 10:
        parts.append('<p><a href="history/">All past incidents</a></p>')
    public = folder / "public"
    write(public / "index.html", layout(config, f"{config['name']} status", "\n".join(parts) + f"\n<script>{SCRIPT}</script>", ""))
    history = "".join(show_event(ev, "../", False, names) for ev in past) or f'<p class="soft">None in the last {DAYS} days.</p>'
    write(public / "history" / "index.html", layout(config, f"Past incidents, {config['name']}", f'<h1>Past incidents</h1><p><a href="../">Current status</a></p>{history}', "../"))
    keep = {ev["id"] for ev in events}
    for ev in events:
        body = f"<h1>{e(ev['name'])}</h1>{show_event(ev, '../../', True, names)}<p><a href=\"../../\">Current status</a></p>"
        write(public / "incidents" / ev["id"] / "index.html", layout(config, f"{ev['name']}, {config['name']} status", body, "../../"))
    for old in (public / "incidents").glob("*/"):
        if old.name not in keep:
            shutil.rmtree(old)
    write(public / "api" / "summary.json", json.dumps(summary, ensure_ascii=False))
    write(public / "api" / "state.json", json.dumps(state, ensure_ascii=False))
    write(public / "_headers", "/api/*\n  Access-Control-Allow-Origin: *\n  Cache-Control: public, max-age=30\n")
    write(public / ".nojekyll", "")
    return summary


# --- verify -----------------------------------------------------------------

def judge_summary(code: int, cors: str | None, data: bytes, origin: str | None = None) -> list[str]:
    """Reasons Fluxer would ignore this summary, by the rules in its server and web app."""
    if not 200 <= code < 300:
        return [f"/api/summary.json answered {code}, Fluxer needs 200"]
    problems = []
    if cors is None or cors.strip() not in ("*", origin):
        problems.append("CORS: send Access-Control-Allow-Origin: * (or the exact origin of your web app) on /api/summary.json")
    if len(data) > 1024 * 1024:
        problems.append("the summary is over 1 MiB")
    try:
        summary = json.loads(data)
    except ValueError:
        return [*problems, "/api/summary.json is not JSON"]
    if not isinstance(summary, dict) or not isinstance((summary.get("status") or {}).get("indicator"), str):
        problems.append("status.indicator must be a string")
        return problems
    if not isinstance(summary.get("events"), list):
        return [*problems, "events must be an array"]
    for event in summary["events"]:
        name = event.get("id") or event.get("name")
        if event.get("status") in ("resolved", "completed"):
            continue
        if not event.get("url"):
            problems.append(f"event {name} has no url, so the app hides it")
        if event.get("type") == "maintenance":
            try:
                if parse_time(event["ends_at"]) - parse_time(event["starts_at"]) < timedelta(seconds=30):
                    raise ValueError
            except (KeyError, TypeError, AttributeError, ValueError, StatusError):
                problems.append(f"maintenance {name} needs an ends_at after starts_at")
            if event.get("status") not in ("scheduled", "in_progress"):
                problems.append(f"maintenance {name} has status {event.get('status')}, use scheduled, in_progress or completed")
        elif event.get("type") == "incident" and event.get("status") not in STATES:
            problems.append(f"incident {name} has status {event.get('status')}, use {', '.join(STATES)}")
    return problems


def verify(address: str, origin: str | None) -> list[str]:
    parts = urlsplit(address)
    if parts.scheme != "https" or not parts.netloc:
        raise StatusError("use the full https address of the status page")
    problems = ["remove the trailing slash from the address you enter in Fluxer"] if address.endswith("/") else []
    request = urllib.request.Request(address.rstrip("/") + "/api/summary.json", headers={"Accept": "application/json", **({"Origin": origin} if origin else {})})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return problems + judge_summary(response.status, response.headers.get("Access-Control-Allow-Origin"), response.read(1024 * 1024 + 1), origin)
    except urllib.error.HTTPError as error:
        return problems + judge_summary(error.code, None, b"", origin)
    except OSError as error:
        raise StatusError(f"could not reach the page: {error}") from error


# --- command line -----------------------------------------------------------

def init_site(folder: Path, name: str, url: str, instance: str) -> None:
    if (folder / "config.json").exists():
        raise StatusError(f"{folder / 'config.json'} exists already")
    host = urlsplit(instance).netloc
    config = {
        "name": name, "url": url.rstrip("/"), "instance": instance.rstrip("/"), "theme_color": "#4641d9", "language": "en", "fail_after": 2,
        "links": [],
        "components": [
            {"id": "web", "name": "Web app", "description": "Opening the chat in a browser or app", "impact": "critical", "check": {"type": "http", "url": f"https://{host}/_health"}},
            {"id": "api", "name": "API", "description": "Signing in, sending and loading messages", "impact": "critical", "check": {"type": "http", "url": f"https://{host}/api/v1/_health"}},
            {"id": "gateway", "name": "Live updates", "description": "New messages, presence and typing", "impact": "major", "check": {"type": "websocket", "url": f"wss://{host}/gateway"}},
        ],
    }
    write(folder / "config.json", json.dumps(config, indent=2) + "\n")
    load_config(folder)
    save_events(folder, [])


def run(args: argparse.Namespace) -> int:
    now = datetime.now(timezone.utc)
    if args.command == "init":
        init_site(args.folder, args.name, args.url, args.instance)
        print(f"wrote {args.folder / 'config.json'}, set the gateway check to endpoints.gateway from {args.instance}/.well-known/fluxer")
    elif args.command == "check":
        for name, reason in check_site(args.folder, now, args.state_from).items():
            print(f"{name}: {reason or 'ok'}")
    elif args.command == "build":
        print(build_site(args.folder, now, load_state(args.folder, args.state_from) if args.state_from else None)["status"]["description"])
    elif args.command == "incident" and args.action == "open":
        print(open_incident(args.folder, args.title, args.impact, args.message, args.component, now)["id"])
    elif args.command == "incident":
        event = update_incident(args.folder, args.id, args.state, args.message, now, args.state_from)
        print(f"{event['id']}: {event['status']}")
    elif args.command == "maintenance":
        print(plan_maintenance(args.folder, args.title, parse_time(args.start), parse_time(args.end), args.message, args.component, now)["id"])
    else:
        problems = verify(args.address, args.origin)
        print("\n".join(problems) or "Fluxer can read this status page")
        return 1 if problems else 0
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="write a starter config.json")
    init.add_argument("folder", type=Path)
    for name in ("name", "url", "instance"):
        init.add_argument("--" + name, required=True)
    for name, text in (("check", "check the instance and rebuild the page"), ("build", "rebuild the page")):
        command = commands.add_parser(name, help=text)
        command.add_argument("folder", type=Path)
        command.add_argument("--state-from", metavar="URL", help="read earlier results from the published api/state.json")
    actions = commands.add_parser("incident", help="open or update an incident").add_subparsers(dest="action", required=True)
    opened = actions.add_parser("open")
    updated = actions.add_parser("update")
    maintenance = commands.add_parser("maintenance", help="announce maintenance")
    for command in (opened, updated, maintenance):
        command.add_argument("folder", type=Path)
        command.add_argument("--message", required=True)
    updated.add_argument("id")
    updated.add_argument("--state-from", metavar="URL", help="find an automatic incident in the published api/state.json")
    updated.add_argument("--state", required=True, choices=STATES)
    opened.add_argument("--impact", required=True, choices=list(IMPACTS))
    for command in (opened, maintenance):
        command.add_argument("--title", required=True)
        command.add_argument("--component", action="append", default=[], metavar="ID")
    for name in ("--start", "--end"):
        maintenance.add_argument(name, required=True, help="such as 2027-01-05T20:00Z")
    check = commands.add_parser("verify", help="test whether Fluxer can read a published page")
    check.add_argument("address")
    check.add_argument("--origin", help="origin of your web app, such as https://chat.example.com")
    try:
        return run(parser.parse_args(argv))
    except (StatusError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
