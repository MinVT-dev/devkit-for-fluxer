"""Tests for skills/fluxer-status-page/scripts/status_page.py."""
import contextlib
import importlib.util
import io
import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("status_page", ROOT / "skills/fluxer-status-page/scripts/status_page.py")
status = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(status)
NOW = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)


def app_reads(summary):
    """What Fluxer's web app keeps, ported from its StatusPage.ts rules."""
    assert isinstance(summary["status"]["indicator"], str) and isinstance(summary["events"], list)
    rank = {"critical": 3, "major": 2, "minor": 1}
    incidents = [e for e in summary["events"] if e["type"] == "incident" and e["status"] != "resolved"]
    incident = max(incidents, key=lambda e: rank.get(e.get("impact"), 0), default=None)
    if incident and not incident.get("url"):
        incident = None
    planned = []
    for event in summary["events"]:
        if event["type"] == "maintenance" and event.get("url") and event.get("ends_at") and event["status"] in ("scheduled", "in_progress"):
            planned.append(event)
    return incident, planned


class Instance(BaseHTTPRequestHandler):
    healthy = True

    def do_GET(self):
        if self.path.startswith("/gw"):
            code = 101 if self.healthy and self.headers.get("Upgrade") == "websocket" and "v=1" in self.path else 503
            self.send_response(code)
            self.end_headers()
            self.close_connection = True
            return
        self.send_response(200 if self.healthy else 502)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, *args):
        pass


class SiteCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.dir = Path(self.folder.name) / "status"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Instance)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        Instance.healthy = True
        base = f"http://127.0.0.1:{self.server.server_port}"
        self.dir.mkdir()
        (self.dir / "config.json").write_text(json.dumps({
            "name": "Example Chat", "url": "https://status.example.com", "instance": "https://chat.example.com", "fail_after": 2,
            "components": [
                {"id": "web", "name": "Web app", "check": {"type": "http", "url": base + "/_health"}},
                {"id": "gateway", "name": "Gateway", "check": {"type": "websocket", "url": base.replace("http", "ws") + "/gw"}},
                {"id": "email", "name": "Email"},
            ],
        }))

    def summary(self):
        return json.loads((self.dir / "public/api/summary.json").read_text())

    def check(self, minutes=0):
        return status.check_site(self.dir, now=NOW + timedelta(minutes=minutes))


class CheckTest(SiteCase):
    def test_healthy_instance(self):
        self.check()
        summary = self.summary()
        self.assertEqual({c["id"]: c["status"] for c in summary["components"]}, {"web": "operational", "gateway": "operational", "email": "operational"})
        self.assertEqual(summary["status"]["indicator"], "none")
        self.assertEqual(app_reads(summary), (None, []))

    def test_outage_opens_after_threshold_and_resolves(self):
        Instance.healthy = False
        self.check()
        self.assertIsNone(app_reads(self.summary())[0], "one failed check must not alarm people")
        self.check(5)
        incident, _ = app_reads(self.summary())
        self.assertEqual(incident["impact"], "major")
        self.assertTrue(incident["url"].startswith("https://status.example.com/incidents/"))
        page = self.dir / "public/incidents" / incident["id"] / "index.html"
        self.assertTrue(page.is_file())
        self.check(10)
        self.assertEqual(len([e for e in self.summary()["events"] if e["type"] == "incident"]), 2, "no duplicate incidents")
        Instance.healthy = True
        self.check(15)
        self.assertIsNone(app_reads(self.summary())[0])
        self.assertIn("resolved", page.read_text().lower())

    def test_person_can_take_over_an_automatic_incident(self):
        Instance.healthy = False
        self.check()
        self.check(5)
        found = app_reads(self.summary())[0]["id"]
        status.update_incident(self.dir, found, "resolved", "False alarm, our checker lost its network.", NOW + timedelta(minutes=6))
        self.check(10)
        self.assertNotIn(found, [e["id"] for e in self.summary()["events"] if e["status"] != "resolved"], "the person's word wins")
        self.assertEqual(len([e for e in self.summary()["events"] if e["id"] == found]), 1)
        Instance.healthy = True
        self.check(15)
        Instance.healthy = False
        self.check(20)
        self.check(25)
        self.assertNotIn(app_reads(self.summary())[0]["id"], (None, found), "a later outage is a new incident")

    def test_incident_of_a_removed_service_closes(self):
        Instance.healthy = False
        self.check()
        self.check(5)
        config = json.loads((self.dir / "config.json").read_text())
        config["components"] = [{"id": "email", "name": "Email"}]
        (self.dir / "config.json").write_text(json.dumps(config))
        self.check(10)
        self.assertIsNone(app_reads(self.summary())[0])

    def test_broken_state_is_ignored(self):
        for raw in ([], {"components": []}, {"components": {"web": 3}}, {"events": [{"id": "x"}]}, {"events": [{"id": "../x", "status": "resolved"}]}):
            self.assertEqual(status.clean_state(raw)["events"], [])

    def test_uptime_counts_only_measured_checks(self):
        self.check()
        Instance.healthy = False
        self.check(5)
        state = json.loads((self.dir / "public/api/state.json").read_text())
        self.assertEqual(state["components"]["web"]["days"], {"2026-12-28": [1, 2]})
        self.assertNotIn("email", state["components"])


class EventTest(SiteCase):
    def test_manual_incident_lifecycle(self):
        event = status.open_incident(self.dir, "Uploads <b>fail</b>", "minor", "Looking into it", ["web"], NOW)
        status.build_site(self.dir, NOW)
        incident, _ = app_reads(self.summary())
        self.assertEqual((incident["id"], incident["status"]), (event["id"], "investigating"))
        self.assertEqual(self.summary()["components"][0]["status"], "degraded_performance")
        html = (self.dir / "public/index.html").read_text()
        self.assertIn("Uploads &lt;b&gt;fail&lt;/b&gt;", html)
        self.assertNotIn("<b>fail", html)
        status.update_incident(self.dir, event["id"], "resolved", "Fixed", NOW + timedelta(hours=1))
        status.build_site(self.dir, NOW + timedelta(hours=1))
        self.assertIsNone(app_reads(self.summary())[0])

    def test_same_title_twice_gets_two_ids(self):
        first = status.open_incident(self.dir, "Down", "major", "a", [], NOW)
        second = status.open_incident(self.dir, "Down", "major", "b", [], NOW)
        self.assertNotEqual(first["id"], second["id"])

    def test_maintenance_moves_with_the_clock(self):
        status.plan_maintenance(self.dir, "Upgrade", NOW + timedelta(hours=1), NOW + timedelta(hours=2), "Short restart", ["web"], NOW)
        for hours, expected in ((0, "scheduled"), (1.5, "in_progress")):
            status.build_site(self.dir, NOW + timedelta(hours=hours))
            _, planned = app_reads(self.summary())
            self.assertEqual([p["status"] for p in planned], [expected])
        self.assertEqual(self.summary()["components"][0]["status"], "under_maintenance")
        status.build_site(self.dir, NOW + timedelta(hours=3))
        self.assertEqual(app_reads(self.summary())[1], [])

    def test_rejects_bad_input(self):
        with self.assertRaises(status.StatusError):
            status.open_incident(self.dir, "x", "huge", "m", [], NOW)
        with self.assertRaises(status.StatusError):
            status.open_incident(self.dir, "x", "minor", "m", ["nope"], NOW)
        with self.assertRaises(status.StatusError):
            status.plan_maintenance(self.dir, "x", NOW, NOW, "m", [], NOW)
        with self.assertRaises(status.StatusError):
            status.update_incident(self.dir, "missing", "resolved", "m", NOW)

    def test_trailing_slash_in_url_is_rejected(self):
        config = json.loads((self.dir / "config.json").read_text())
        (self.dir / "config.json").write_text(json.dumps({**config, "url": "https://status.example.com/"}))
        with self.assertRaisesRegex(status.StatusError, "slash"):
            status.build_site(self.dir, NOW)


class VerifyTest(unittest.TestCase):
    good = {"status": {"indicator": "none"}, "events": []}

    def problems(self, code=200, cors="*", body=None):
        return " | ".join(status.judge_summary(code, cors, json.dumps(self.good if body is None else body).encode()))

    def test_accepts_good_page(self):
        self.assertEqual(self.problems(), "")

    def test_names_each_reason_the_app_ignores_a_page(self):
        self.assertIn("CORS", self.problems(cors=None))
        self.assertIn("404", self.problems(code=404))
        self.assertIn("indicator", self.problems(body={"status": {}, "events": []}))
        event = {"id": "1", "name": "n", "type": "incident", "status": "investigating", "impact": "major", "starts_at": "2026-01-01T00:00:00Z"}
        self.assertIn("url", self.problems(body={**self.good, "events": [event]}))
        maintenance = {**event, "type": "maintenance", "status": "scheduled", "url": "https://x"}
        self.assertIn("ends_at", self.problems(body={**self.good, "events": [maintenance]}))


class ColourTest(unittest.TestCase):
    def test_accent_is_readable_on_both_themes(self):
        for accent in ("#4641d9", "#ffee00", "#000000", "#ffffff"):
            for background in (status.LIGHT_BG, status.DARK_BG):
                self.assertGreaterEqual(status.contrast(status.readable(accent, background), background), 4.5)


class CliTest(unittest.TestCase):
    def test_init_then_build(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            target = Path(folder) / "s"
            self.assertEqual(status.main(["init", str(target), "--name", "My Chat", "--url", "https://status.example.com", "--instance", "https://chat.example.com"]), 0)
            self.assertEqual(status.main(["build", str(target)]), 0)
            self.assertTrue((target / "public/index.html").is_file())
            self.assertIn("Access-Control-Allow-Origin: *", (target / "public/_headers").read_text())
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(status.main(["init", str(target), "--name", "x", "--url", "https://a.b", "--instance", "https://c.d"]), 1, "must not overwrite")


if __name__ == "__main__":
    unittest.main()
