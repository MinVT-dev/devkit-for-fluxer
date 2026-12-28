#!/usr/bin/env python3
"""Regenerate the endpoint index of the fluxer-api skill from a Fluxer checkout.

Maintainer tool. It keeps facts only (methods, paths, auth, field names, types,
limits, rate limits, error codes) and links to the official docs for the prose.

    python3 scripts/build_index.py --fluxer /path/to/fluxer
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "fluxer-api"
DOCS_URL = "https://docs.fluxer.com"
METHODS = ("get", "post", "put", "patch", "delete")
ROUTE = re.compile(r"<RouteHeader\s+([^>]*?)/?>")
RATE = [
    re.compile(r"rate limit is ([\d,]+) requests? per ([^,.]+?),? on the (?:shared )?`([^`]+)`"),
    re.compile(r"`([^`]+)` bucket allows ([\d,]+) requests? per ([^,.]+)"),
]


def slugify(heading: str) -> str:
    text = re.sub(r"<[^>]+>", "", heading).strip().lower()
    return re.sub(r"\s+", "-", re.sub(r"[^\w\s-]", "", text))


def norm(path: str) -> str:
    """Compare paths by shape: parameter names differ between docs and spec."""
    return re.sub(r"\{[^}]*\}", "{}", path.removeprefix("/v1").rstrip("/")) or "/"


def read_docs(docs: Path) -> dict[tuple[str, str], dict]:
    found: dict[tuple[str, str], dict] = {}
    for file in sorted([*docs.rglob("*.mdx"), *docs.rglob("*.md")]):
        page = "/" + str(file.relative_to(docs).with_suffix("")).removesuffix("index").rstrip("/") + "/"
        for section in re.split(r"(?m)^(?=## )", file.read_text(encoding="utf-8")):
            route = ROUTE.search(section)
            if not route:
                continue
            attrs = route.group(1)
            method = re.search(r'method="(\w+)"', attrs)
            path = re.search(r'path="([^"]+)"', attrs)
            if not method or not path:
                continue
            entry = {"doc": f"{page}#{slugify(section.splitlines()[0][3:])}", "path": path.group(1)}
            for flag in ("auditReason", "unauthenticated", "bot", "mfa"):
                if re.search(rf"\b{flag}\b", re.sub(r'"[^"]*"', "", attrs)):
                    entry[flag] = True
            first, second = (r.search(section) for r in RATE)
            if first:
                entry["rate"] = {"limit": int(first[1].replace(",", "")), "per": first[2].strip(), "bucket": first[3]}
            elif second:
                entry["rate"] = {"limit": int(second[2].replace(",", "")), "per": second[3].strip(), "bucket": second[1]}
            found[(method.group(1).upper(), norm(path.group(1)))] = entry
    return found


class Schemas:
    def __init__(self, components: dict):
        self.all = components.get("schemas", {})

    def resolve(self, node: dict, depth: int = 0) -> dict:
        while "$ref" in node and depth < 12:
            node = self.all.get(node["$ref"].rsplit("/", 1)[-1], {})
            depth += 1
        return node

    def label(self, node: dict) -> str:
        """Short type label, such as `snowflake`, `string(1-80)` or `array[RichEmbedRequest]`."""
        if "$ref" in node:
            name = node["$ref"].rsplit("/", 1)[-1]
            if name in ("SnowflakeType", "SnowflakeStringType"):
                return "snowflake"
            target = self.resolve(node)
            return name if target.get("type") == "object" or "properties" in target else self.label(target) or name
        options = node.get("anyOf") or node.get("oneOf")
        if options:
            labels = [self.label(option) for option in options]
            nullable = "null" in labels
            rest = list(dict.fromkeys(label for label in labels if label != "null"))
            return ("?" if nullable else "") + "|".join(rest[:4])
        if "allOf" in node:
            return "&".join(self.label(option) for option in node["allOf"][:3])
        kind = node.get("type", "any")
        if isinstance(kind, list):
            nullable = "null" in kind
            rest = [item for item in kind if item != "null"]
            return ("?" if nullable else "") + self.label({**node, "type": rest[0] if len(rest) == 1 else "|".join(rest)})
        if "const" in node:
            return json.dumps(node["const"])
        if "enum" in node:
            values = [str(value) for value in node["enum"]]
            return "enum(" + ",".join(values[:12]) + (",…" if len(values) > 12 else "") + ")"
        if kind == "array":
            size = f"(max {node['maxItems']})" if "maxItems" in node else ""
            return f"array[{self.label(node.get('items', {}))}]{size}"
        low, high = node.get("minLength", node.get("minimum")), node.get("maxLength", node.get("maximum"))
        if kind in ("string", "integer", "number") and high is not None and abs(high) < 10**12:
            return f"{kind}({low if low is not None else ''}-{high})"
        return str(kind)

    def fields(self, node: dict) -> list[dict]:
        node = self.resolve(node)
        if "allOf" in node:
            return [field for part in node["allOf"] for field in self.fields(part)]
        options = node.get("anyOf") or node.get("oneOf")
        if options and "properties" not in node:
            merged: dict[str, dict] = {}
            for option in options:
                for field in self.fields(option):
                    merged.setdefault(field["name"], {**field, "required": False})
            return list(merged.values())
        required = set(node.get("required", []))
        return [
            {"name": name, "type": self.label(value), "required": name in required}
            for name, value in node.get("properties", {}).items()
        ]


AUTH = {"botToken": "bot", "sessionToken": "user", "bearerToken": "bearer", "adminApiKey": "admin"}


def auth_of(operation: dict) -> list[str]:
    labels: list[str] = []
    for option in operation.get("security") or []:
        for scheme, scopes in option.items():
            labels.append(f"oauth2:{'+'.join(scopes)}" if scheme == "oauth2Token" and scopes else AUTH.get(scheme, "oauth2"))
    return list(dict.fromkeys(labels))


def read_spec(path: Path, docs: dict, admin: bool) -> list[dict]:
    spec = json.loads(path.read_text(encoding="utf-8"))
    schemas = Schemas(spec["components"])
    rows = []
    for route, operations in spec["paths"].items():
        if admin and not route.startswith("/admin"):
            continue
        for method in METHODS:
            operation = operations.get(method)
            if operation is None:
                continue
            doc = docs.get((method.upper(), norm(route)), {})
            row = {
                "id": operation["operationId"],
                "method": method.upper(),
                "path": "/v1" + route,
                "summary": operation.get("summary") or operation["operationId"].replace("_", " ").capitalize(),
                "tag": operation.get("tags", ["Other"])[0],
                "auth": auth_of(operation),
            }
            if admin:
                acl = re.search(r"`([a-z_]+:[a-z_:]+)`", operation.get("description", ""))
                row["tag"] = "Admin " + (route.split("/")[2] if len(route.split("/")) > 2 else "")
                if acl:
                    row["acl"] = acl.group(1)
            for place in ("path", "query", "header"):
                params = [
                    {"name": p["name"], "type": schemas.label(p.get("schema", {})), "required": bool(p.get("required"))}
                    for p in operation.get("parameters", [])
                    if p.get("in") == place
                ]
                if params:
                    row[place + "_params"] = params
            content = (operation.get("requestBody") or {}).get("content", {})
            for media, value in content.items():
                if media == "application/json" or (len(content) == 1):
                    row["body"] = schemas.fields(value.get("schema", {}))
                    if media != "application/json":
                        row["body_type"] = media
            if "multipart/form-data" in content and len(content) > 1:
                row["multipart"] = True
            for status, response in sorted(operation.get("responses", {}).items()):
                if status.startswith("2"):
                    body = (response.get("content") or {}).get("application/json", {}).get("schema")
                    row["returns"] = f"{status} {schemas.label(body)}" if body else status
                    break
            if operation.get("deprecated"):
                row["deprecated"] = True
            if "x-fluxer-experiment" in operation:
                row["experiment"] = operation["x-fluxer-experiment"]
            for key, target in (("doc", "doc"), ("rate", "rate"), ("auditReason", "audit_reason")):
                if key in doc:
                    row[target] = doc[key]
            if not row["auth"]:
                if route.startswith("/webhooks/{webhook_id}/{token}"):
                    row["auth"] = ["webhook-token"]
                elif route.startswith("/oauth2/token") or route == "/oauth2/introspect":
                    row["auth"] = ["client-credentials"]
                elif doc.get("bot"):
                    row["auth"] = ["bot"]
                elif doc.get("unauthenticated"):
                    row["auth"] = ["none"]
            rows.append(row)
    return rows


def read_errors(docs: Path) -> tuple[dict[str, str], list[str]]:
    text = (docs / "http-api" / "errors.md").read_text(encoding="utf-8")
    api, _, validation = text.partition("## Validation error codes")
    api = api.partition("## API error codes")[2]
    codes = dict(re.findall(r"(?m)^\| `([A-Z][A-Z0-9_]+)` \| (.+?) \|\s*$", api))
    field_codes = sorted(set(re.findall(r"(?m)^\| `?([A-Z][A-Z0-9_]{3,})`? \|", validation)))
    return dict(sorted(codes.items())), field_codes


def read_permissions(docs: Path) -> dict[str, int]:
    text = (docs / "http-api" / "permissions.mdx").read_text(encoding="utf-8")
    return {name: int(bit) for bit, name in re.findall(r"(?m)^\| 1 &lt;&lt; (\d+) \| ([A-Z_]+)", text)}


def field_cell(fields: list[dict]) -> str:
    return ", ".join(f"`{f['name']}{'' if f['required'] else '?'}`" for f in fields) or "none"


def write_markdown(rows: list[dict], out: Path) -> list[tuple[str, str, int]]:
    for old in out.glob("*.md"):
        old.unlink()
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault("Admin API" if row["tag"].startswith("Admin ") else row["tag"], []).append(row)
    listing = []
    for tag, items in sorted(groups.items()):
        name = slugify(tag.replace("(", "").replace(")", "")) + ".md"
        lines = [f"# {tag} endpoints", "", "Generated by `scripts/build_index.py`. `?` marks an optional field. Paths are relative to `endpoints.api_public`.", ""]
        lines += ["| Method and path | What it does | Auth | Query and body fields | Rate limit |", "| --- | --- | --- | --- | --- |"]
        for row in items:
            extra = []
            if row.get("query_params"):
                extra.append("query " + field_cell(row["query_params"]))
            if row.get("body"):
                extra.append("body " + field_cell(row["body"]))
            rate = row.get("rate")
            summary = f"[{row['summary']}]({DOCS_URL}{row['doc']})" if row.get("doc") else row["summary"]
            notes = [n for n in ("deprecated" if row.get("deprecated") else "", "audit reason" if row.get("audit_reason") else "", f"ACL `{row['acl']}`" if row.get("acl") else "") if n]
            lines.append(
                f"| `{row['method']} {row['path']}` | {summary}{' (' + ', '.join(notes) + ')' if notes else ''} | "
                f"{', '.join(row['auth']) or 'see docs'} | {'; '.join(extra) or 'none'} | "
                f"{str(rate['limit']) + ' per ' + rate['per'] if rate else 'see docs'} |"
            )
        (out / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        listing.append((tag, name, len(items)))
    return listing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fluxer", type=Path, required=True, help="path to a checkout of fluxerapp/fluxer")
    args = parser.parse_args()
    docs_dir = args.fluxer / "fluxer_docs/src/content/docs"
    docs = read_docs(docs_dir)
    rows = read_spec(args.fluxer / "fluxer_api/src/api/openapi/openapi.json", docs, admin=False)
    known = {(row["method"], row["path"]) for row in rows}
    rows += [r for r in read_spec(args.fluxer / "fluxer_admin/openapi-admin.json", docs, admin=True) if (r["method"], r["path"]) not in known]
    errors, field_errors = read_errors(docs_dir)
    commit = subprocess.run(["git", "-C", str(args.fluxer), "log", "-1", "--format=%H %cs"], capture_output=True, text=True, check=True).stdout.split()
    index = {
        "source": {"repository": "https://github.com/fluxerapp/fluxer", "commit": commit[0], "date": commit[1]},
        "docs": DOCS_URL,
        "permissions": read_permissions(docs_dir),
        "errors": errors,
        "field_errors": field_errors,
        "endpoints": rows,
    }
    target = SKILL / "data" / "index.json"
    head = {k: v for k, v in index.items() if k != "endpoints"}
    body = ",\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in rows)
    target.write_text(json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "endpoints": [\n' + body + "\n]}\n", encoding="utf-8")
    listing = write_markdown(rows, SKILL / "references" / "endpoints")
    with_doc = sum("doc" in row for row in rows)
    print(f"{len(rows)} endpoints, {with_doc} linked to docs, {sum('rate' in r for r in rows)} with rate limits")
    print(f"{len(errors)} error codes, {len(field_errors)} field codes, {len(index['permissions'])} permissions")
    for tag, name, count in listing:
        print(f"| {tag} | {count} | [{name}](references/endpoints/{name}) |")


if __name__ == "__main__":
    main()
