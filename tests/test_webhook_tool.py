"""Tests for skills/fluxer-webhooks/scripts/fluxer_webhook.py against a local server."""
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("fluxer_webhook", ROOT / "skills/fluxer-webhooks/scripts/fluxer_webhook.py")
hook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hook)
TOKEN = "s3cret-token"


class Handler(BaseHTTPRequestHandler):
    seen: list = []
    replies: list = []

    def handle_any(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.seen.append((self.command, self.path, dict(self.headers), body))
        status, payload = self.replies.pop(0) if self.replies else (204, None)
        data = json.dumps(payload).encode() if payload is not None else b""
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = handle_any

    def log_message(self, *args):
        pass


class ValidateTest(unittest.TestCase):
    def problems(self, body):
        return " | ".join(hook.validate(body))

    def test_good_message(self):
        self.assertEqual(hook.validate({"content": "hi", "embeds": [{"title": "t", "fields": [{"name": "a", "value": "b"}]}]}), [])

    def test_empty_message(self):
        self.assertIn("nothing to post", self.problems({"username": "x"}))

    def test_limits_name_the_field(self):
        text = self.problems({"content": "x" * 4001, "embeds": [{"title": "x" * 257, "fields": [{"name": "", "value": "v"}] * 26, "footer": {"text": "x" * 2049}}] * 11})
        for part in ("content", "embeds: 11", "embeds[0].title", "embeds[0].fields: 26", "embeds[0].fields[0].name", "embeds[0].footer.text"):
            self.assertIn(part, text)

    def test_colour_must_be_integer(self):
        self.assertIn("embeds[0].color", self.problems({"embeds": [{"title": "t", "color": "#4641d9"}]}))

    def test_discord_only_features_are_called_out(self):
        self.assertIn("components", self.problems({"content": "x", "components": []}))

    def test_wrong_types_are_reported_not_crashes(self):
        for body in ({"embeds": {"title": "x"}}, {"embeds": ["x"]}, {"embeds": [{"fields": "x"}]}, {"embeds": [{"footer": "x"}]}, {"content": "x", "allowed_mentions": "x"}, {"content": 5}):
            self.assertTrue(hook.validate(body), body)

    def test_allowed_mentions_conflict(self):
        self.assertIn("parse", self.problems({"content": "x", "allowed_mentions": {"parse": ["users"], "users": ["1"]}}))


class UrlTest(unittest.TestCase):
    def test_strips_suffix_and_rejects_non_webhooks(self):
        self.assertEqual(hook.parse_url(f"https://fluxer.com/api/webhooks/12/{TOKEN}/slack"), f"https://fluxer.com/api/webhooks/12/{TOKEN}")
        for bad in ("https://fluxer.com/api", "http://fluxer.com/api/webhooks/1/x", "https://discord.com/api/webhooks/1/x"):
            with self.assertRaises(hook.HookError):
                hook.parse_url(bad)

    def test_errors_never_contain_the_token(self):
        with self.assertRaises(hook.HookError) as caught:
            hook.parse_url(f"http://fluxer.com/api/webhooks/1/{TOKEN}")
        self.assertNotIn(TOKEN, str(caught.exception))


class SendTest(unittest.TestCase):
    def setUp(self):
        Handler.seen, Handler.replies = [], []
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/api/webhooks/12/{TOKEN}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def cli(self, *argv, url=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"FLUXER_WEBHOOK_URL": url or self.url}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = hook.main(list(argv))
        self.assertNotIn(TOKEN, out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def test_send_waits_and_reports_id(self):
        Handler.replies = [(200, {"id": "99", "channel_id": "5"})]
        code, out, _ = self.cli("send", "--content", "hello @everyone")
        self.assertEqual((code, "99" in out), (0, True))
        method, path, headers, body = Handler.seen[0]
        self.assertEqual((method, path), ("POST", f"/api/webhooks/12/{TOKEN}?wait=true"))
        self.assertNotIn("Authorization", headers)
        sent = json.loads(body)
        self.assertEqual(sent["content"], "hello @everyone")
        self.assertTrue(sent["nonce"])

    def test_retries_429_with_same_nonce(self):
        Handler.replies = [(429, {"code": "RATE_LIMITED", "retry_after": 0.01}), (200, {"id": "1"})]
        code, _, _ = self.cli("send", "--content", "x")
        self.assertEqual(code, 0)
        first, second = (json.loads(s[3])["nonce"] for s in Handler.seen)
        self.assertEqual(first, second)

    def test_invalid_payload_sends_nothing(self):
        code, _, err = self.cli("send", "--content", "x" * 5000)
        self.assertEqual((code, Handler.seen), (1, []))
        self.assertIn("content", err)

    def test_dry_run_sends_nothing(self):
        code, out, _ = self.cli("send", "--content", "x", "--dry-run")
        self.assertEqual((code, Handler.seen), (0, []))
        self.assertIn('"content": "x"', out)

    def test_api_error_is_explained(self):
        Handler.replies = [(400, {"code": "INVALID_FORM_BODY", "message": "Invalid", "errors": [{"path": "embeds.0.title", "code": "STRING_LENGTH_INVALID"}]})]
        code, _, err = self.cli("send", "--content", "x")
        self.assertEqual(code, 1)
        self.assertIn("embeds.0.title", err)

    def test_multipart_file(self):
        Handler.replies = [(200, {"id": "1"})]
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "log.txt"
            file.write_text("line")
            code, _, _ = self.cli("send", "--content", "x", "--file", str(file))
        self.assertEqual(code, 0)
        _, _, headers, body = Handler.seen[0]
        self.assertIn("multipart/form-data", headers["Content-Type"])
        self.assertIn(b'name="files[0]"; filename="log.txt"', body)
        self.assertIn(b'name="payload_json"', body)

    def test_edit_and_delete(self):
        Handler.replies = [(200, {"id": "7"}), (204, None)]
        self.assertEqual(self.cli("edit", "7", "--content", "new")[0], 0)
        self.assertEqual(self.cli("delete", "7")[0], 0)
        self.assertEqual([(s[0], s[1].rsplit("/", 1)[1]) for s in Handler.seen], [("PATCH", "7"), ("DELETE", "7")])


if __name__ == "__main__":
    unittest.main()
