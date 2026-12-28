"""Tests for skills/fluxer-api/scripts/fluxer_api.py (standard library only)."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("fluxer_api", ROOT / "skills/fluxer-api/scripts/fluxer_api.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


class IndexTest(unittest.TestCase):
    index = tool.load_index()

    def test_index_covers_public_and_admin_api(self):
        paths = {(e["method"], e["path"]) for e in self.index["endpoints"]}
        self.assertIn(("POST", "/v1/channels/{channel_id}/messages"), paths)
        self.assertIn(("POST", "/v1/webhooks/{webhook_id}/{token}"), paths)
        self.assertTrue(any(p.startswith("/v1/admin/") for _, p in paths))
        self.assertEqual(len(paths), len(self.index["endpoints"]), "duplicate endpoints")

    def test_execute_webhook_facts(self):
        hook = tool.find(self.index, "POST /v1/webhooks/{webhook_id}/{token}")[0]
        self.assertEqual(hook["auth"], ["webhook-token"])
        self.assertEqual((hook["rate"]["limit"], hook["rate"]["per"]), (60, "minute"))
        self.assertIn("wait", [p["name"] for p in hook["query_params"]])

    def test_every_doc_link_is_absolute_path(self):
        for endpoint in self.index["endpoints"]:
            if "doc" in endpoint:
                self.assertTrue(endpoint["doc"].startswith("/"), endpoint["doc"])


class LookupTest(unittest.TestCase):
    index = tool.load_index()

    def test_find_accepts_concrete_ids_missing_prefix_and_operation_id(self):
        by_real_path = tool.find(self.index, "get /channels/123/messages")
        self.assertEqual(by_real_path[0]["path"], "/v1/channels/{channel_id}/messages")
        self.assertEqual(tool.find(self.index, by_real_path[0]["id"]), by_real_path)

    def test_find_prefers_literal_segments(self):
        self.assertEqual(tool.find(self.index, "GET /users/@me")[0]["path"], "/v1/users/@me")

    def test_find_without_method_returns_every_method(self):
        methods = {e["method"] for e in tool.find(self.index, "/webhooks/1")}
        self.assertEqual(methods, {"GET", "PATCH", "DELETE"})

    def test_search_ranks_and_filters_by_bot(self):
        hits = tool.search(self.index, ["ban", "member"], bot_only=True)
        self.assertTrue(hits)
        self.assertTrue(all("bot" in h["auth"] for h in hits))
        self.assertIn("/bans", hits[0]["path"])

    def test_search_no_match_is_empty(self):
        self.assertEqual(tool.search(self.index, ["zzzznothing"]), [])


class HelperTest(unittest.TestCase):
    index = tool.load_index()

    def test_permissions_round_trip(self):
        bits = tool.encode_permissions(self.index, ["VIEW_CHANNEL", "send_messages"])
        self.assertEqual(bits, (1 << 10) | (1 << 11))
        self.assertEqual(tool.decode_permissions(self.index, bits | (1 << 60)), (["VIEW_CHANNEL", "SEND_MESSAGES"], 1 << 60))

    def test_unknown_permission_suggests(self):
        with self.assertRaisesRegex(tool.ToolError, "SEND_MESSAGES"):
            tool.encode_permissions(self.index, ["SEND_MESAGES"])

    def test_snowflake_uses_fluxer_epoch(self):
        self.assertEqual(tool.snowflake_time(0).isoformat(), "2015-01-01T00:00:00+00:00")
        with self.assertRaises(tool.ToolError):
            tool.snowflake_time(1 << 63)

    def test_base_url_requires_https_except_loopback(self):
        self.assertEqual(tool.origin("chat.example.com"), "https://chat.example.com")
        self.assertEqual(tool.origin("http://localhost:8080/x"), "http://localhost:8080")
        for bad in ("http://chat.example.com", "file:///etc/passwd", "https://u:p@example.com"):
            with self.assertRaises(tool.ToolError):
                tool.origin(bad)

    def test_describe_live_schema(self):
        spec = {
            "paths": {"/x/{id}": {"post": {"operationId": "x", "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/A"}}}}, "responses": {}}}},
            "components": {"schemas": {"A": {"type": "object", "properties": {"b": {"$ref": "#/components/schemas/B"}}}, "B": {"type": "object", "properties": {"a": {"$ref": "#/components/schemas/A"}}}}},
        }
        found = tool.live_operation(spec, "POST", "/v1/x/{id}")
        self.assertEqual(sorted(found["schemas"]), ["A", "B"])
        json.dumps(found)


if __name__ == "__main__":
    unittest.main()
