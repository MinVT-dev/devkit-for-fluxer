#!/usr/bin/env python3
"""Look up Fluxer HTTP API facts: endpoints, error codes, permissions, snowflakes.

Works offline from data/index.json. Only `discover` and `--live` use the network,
and only to GET public documents from the instance you name. Never sends a token.

    fluxer_api.py search send message --bot
    fluxer_api.py show POST /channels/123/messages
    fluxer_api.py show execute_webhook --live chat.example.com
    fluxer_api.py error UNKNOWN_WEBHOOK
    fluxer_api.py permissions VIEW_CHANNEL SEND_MESSAGES
    fluxer_api.py permissions 3072
    fluxer_api.py snowflake 1501314400000098182
    fluxer_api.py discover fluxer.com
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

INDEX = Path(__file__).resolve().parent.parent / "data" / "index.json"
EPOCH = datetime(2015, 1, 1, tzinfo=timezone.utc)
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
MAX_BYTES = 20_000_000


class ToolError(Exception):
    """A problem to show the user without a traceback."""


def load_index(path: Path = INDEX) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --- endpoints -------------------------------------------------------------

def segments(path: str) -> list[str]:
    path = "/" + path.strip().split("?")[0].strip("/")
    return [part for part in path.removeprefix("/v1/").split("/") if part]


def find(index: dict, query: str) -> list[dict]:
    """Match an operation ID, or a path with real or templated IDs and an optional method."""
    query = query.strip()
    method = None
    first, _, rest = query.partition(" ")
    if first.upper() in METHODS and rest:
        method, query = first.upper(), rest
    if "/" not in query:
        return [e for e in index["endpoints"] if e["id"] == query]
    wanted = segments(query)
    scored = []
    for endpoint in index["endpoints"]:
        have = segments(endpoint["path"])
        if len(have) != len(wanted) or (method and endpoint["method"] != method):
            continue
        literal = 0
        for a, b in zip(have, wanted):
            if a == b and not a.startswith("{"):
                literal += 1
            elif not a.startswith("{"):
                break
        else:
            scored.append((literal, endpoint))
    best = max((score for score, _ in scored), default=0)
    return [endpoint for score, endpoint in scored if score == best]


def search(index: dict, words: list[str], bot_only: bool = False, tag: str | None = None) -> list[dict]:
    words = [word.lower() for word in words]
    hits = []
    for position, endpoint in enumerate(index["endpoints"]):
        if bot_only and "bot" not in endpoint["auth"]:
            continue
        if tag and tag.lower() not in endpoint["tag"].lower():
            continue
        title = f"{endpoint['summary']} {endpoint['id']}".lower()
        path = endpoint["path"].lower()
        fields = " ".join(f["name"] for f in endpoint.get("body", []) + endpoint.get("query_params", [])).lower()
        score = 0
        for word in words:
            points = 4 * (re.search(rf"(?<![a-z]){re.escape(word)}", title) is not None) + 3 * (word in path) + (word in fields)
            if not points:
                break
            score += points
        else:
            admin = endpoint["path"].startswith("/v1/admin")
            hits.append((-score, admin, len(endpoint["path"]), position, endpoint))
    return [hit[-1] for hit in sorted(hits, key=lambda hit: hit[:-1])]


def render(endpoint: dict, docs: str) -> str:
    lines = [f"{endpoint['method']} {endpoint['path']}", f"  {endpoint['summary']}  [{endpoint['id']}]"]
    lines.append(f"  auth: {', '.join(endpoint['auth']) or 'not stated in the spec, check the docs'}")
    if endpoint.get("acl"):
        lines.append(f"  admin ACL: {endpoint['acl']}")
    for key, label in (("path_params", "path"), ("query_params", "query"), ("header_params", "headers"), ("body", "body")):
        if endpoint.get(key):
            suffix = f" ({endpoint['body_type']})" if key == "body" and endpoint.get("body_type") else ""
            lines.append(f"  {label}{suffix}:")
            lines += [f"    {f['name']}{'' if f['required'] else '?'}: {f['type']}" for f in endpoint[key]]
    if endpoint.get("multipart"):
        lines.append("  files: multipart/form-data with payload_json and files[n]")
    if endpoint.get("returns"):
        lines.append(f"  returns: {endpoint['returns']}")
    if endpoint.get("rate"):
        rate = endpoint["rate"]
        lines.append(f"  rate limit: {rate['limit']} per {rate['per']} (bucket {rate['bucket']})")
    if endpoint.get("audit_reason"):
        lines.append("  accepts X-Audit-Log-Reason")
    if endpoint.get("deprecated"):
        lines.append("  DEPRECATED")
    if endpoint.get("experiment"):
        lines.append(f"  experiment: {endpoint['experiment']}")
    if endpoint.get("doc"):
        lines.append(f"  docs: {docs}{endpoint['doc']}")
    return "\n".join(lines)


# --- permissions and snowflakes ---------------------------------------------

def encode_permissions(index: dict, names: list[str]) -> int:
    known = index["permissions"]
    total = 0
    for name in names:
        name = name.upper()
        if name not in known:
            close = difflib.get_close_matches(name, known, 3)
            raise ToolError(f"unknown permission {name}" + (f", did you mean {', '.join(close)}?" if close else ""))
        total |= 1 << known[name]
    return total


def decode_permissions(index: dict, bits: int) -> tuple[list[str], int]:
    names = [name for name, bit in index["permissions"].items() if bits >> bit & 1]
    return names, bits & ~encode_permissions(index, names)


def snowflake_time(value: int) -> datetime:
    if not 0 <= value < 1 << 63:
        raise ToolError("a snowflake is between 0 and 9223372036854775807")
    return EPOCH + timedelta(milliseconds=value >> 22)


# --- live instance ----------------------------------------------------------

def origin(address: str) -> str:
    parts = urlsplit(address if "://" in address else "https://" + address)
    if parts.username or parts.password:
        raise ToolError("leave credentials out of the address")
    loopback = parts.hostname in ("localhost", "127.0.0.1", "::1")
    if not parts.hostname or not (parts.scheme == "https" or (parts.scheme == "http" and loopback)):
        raise ToolError("use an https address, or http on localhost")
    return f"{parts.scheme}://{parts.netloc}"


def get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "devkit-for-fluxer"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read(MAX_BYTES + 1)
    except (urllib.error.URLError, TimeoutError) as error:
        raise ToolError(f"could not read {url}: {error}") from error
    if len(data) > MAX_BYTES:
        raise ToolError(f"{url} is larger than expected")
    try:
        return json.loads(data)
    except ValueError as error:
        raise ToolError(f"{url} is not JSON, is this a Fluxer instance?") from error


def discover(address: str) -> dict:
    base = origin(address)
    document = get_json(base + "/.well-known/fluxer")
    if "endpoints" not in document:
        raise ToolError(f"{base} has no Fluxer discovery document")
    return document


def live_operation(spec: dict, method: str, path: str) -> dict:
    """The full operation from an instance's OpenAPI document plus every schema it uses."""
    shape = [("{}" if s.startswith("{") else s) for s in segments(path)]
    for route, operations in spec["paths"].items():
        if [("{}" if s.startswith("{") else s) for s in segments(route)] == shape and method.lower() in operations:
            operation = operations[method.lower()]
            break
    else:
        raise ToolError(f"this instance has no {method} {path}")
    schemas, queue = {}, [operation]
    while queue:
        for name in re.findall(r'"#/components/schemas/([^"]+)"', json.dumps(queue.pop())):
            if name not in schemas and name in spec["components"]["schemas"]:
                schemas[name] = spec["components"]["schemas"][name]
                queue.append(schemas[name])
    return {"method": method, "path": route, "operation": operation, "schemas": schemas}


# --- command line -----------------------------------------------------------

def run(args: argparse.Namespace) -> str:
    index = load_index()
    if args.command == "search":
        hits = search(index, args.words, args.bot, args.tag)
        if not hits:
            raise ToolError("nothing matches, try fewer or shorter words")
        lines = [f"{h['method']:6} {h['path']}  -  {h['summary']}  ({', '.join(h['auth']) or 'see docs'})" for h in hits[: args.limit]]
        if len(hits) > args.limit:
            lines.append(f"... {len(hits) - args.limit} more, raise --limit or add a word")
        return "\n".join(lines)
    if args.command == "show":
        query = " ".join(args.endpoint)
        found = find(index, query)
        if args.live:
            if len(found) != 1:
                raise ToolError("with --live, name one endpoint, such as: show POST /channels/1/messages --live HOST")
            base = discover(args.live)["endpoints"]["api_public"].rstrip("/")
            return json.dumps(live_operation(get_json(base + "/v1/openapi.json"), found[0]["method"], found[0]["path"]), indent=2)
        if not found:
            close = difflib.get_close_matches(query, [e["id"] for e in index["endpoints"]], 3)
            raise ToolError("no such endpoint" + (f", did you mean {', '.join(close)}?" if close else ", try search"))
        return "\n\n".join(render(endpoint, index["docs"]) for endpoint in found)
    if args.command == "tags":
        counts: dict[str, int] = {}
        for endpoint in index["endpoints"]:
            counts[endpoint["tag"]] = counts.get(endpoint["tag"], 0) + 1
        return "\n".join(f"{count:4}  {tag}" for tag, count in sorted(counts.items()))
    if args.command == "error":
        code = args.code.upper()
        if code in index["errors"]:
            return f"{code}: {index['errors'][code]}\n  docs: {index['docs']}/http-api/errors/"
        if code in index["field_errors"]:
            return f"{code}: a field code inside a 400 INVALID_FORM_BODY `errors` array, read its `path` to see which field failed"
        near = [c for c in [*index["errors"], *index["field_errors"]] if code in c] or difflib.get_close_matches(code, [*index["errors"], *index["field_errors"]], 5)
        raise ToolError(f"unknown code {code}" + (f", similar: {', '.join(near[:8])}" if near else ""))
    if args.command == "permissions":
        if len(args.values) == 1 and args.values[0].isdigit():
            names, unknown = decode_permissions(index, int(args.values[0]))
            return "\n".join([*names, *([f"undefined bits: {unknown}"] if unknown else [])]) or "none"
        if not args.values:
            return "\n".join(f"1 << {bit:<2}  {name}" for name, bit in index["permissions"].items())
        return str(encode_permissions(index, args.values))
    if args.command == "snowflake":
        return snowflake_time(args.id).isoformat(timespec="milliseconds")
    document = discover(args.instance)
    keep = {k: document.get(k) for k in ("version", "endpoints", "features")}
    keep["legal"] = document.get("app_public", {}).get("legal")
    branding = document.get("app_public", {}).get("branding", {})
    keep["status_page"] = {k: v for k, v in branding.items() if k.startswith("status_page")}
    return json.dumps(keep, indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    find_cmd = commands.add_parser("search", help="find endpoints by words")
    find_cmd.add_argument("words", nargs="+")
    find_cmd.add_argument("--bot", action="store_true", help="only endpoints a bot token can call")
    find_cmd.add_argument("--tag", help="only this tag, see `tags`")
    find_cmd.add_argument("--limit", type=int, default=20)
    show = commands.add_parser("show", help="fields, auth and rate limit of an endpoint")
    show.add_argument("endpoint", nargs="+", help="operation ID, or [METHOD] PATH")
    show.add_argument("--live", metavar="HOST", help="read the full schema from this instance instead")
    commands.add_parser("tags", help="list endpoint groups")
    commands.add_parser("error", help="explain an error code").add_argument("code")
    commands.add_parser("permissions", help="names to integer, integer to names, or list all").add_argument("values", nargs="*")
    commands.add_parser("snowflake", help="creation time of an ID").add_argument("id", type=int)
    commands.add_parser("discover", help="endpoints of an instance").add_argument("instance")
    try:
        print(run(parser.parse_args(argv)))
    except ToolError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
