"""Tests for skills/fluxer-instance-pages/scripts/build_pages.py."""
import contextlib
import copy
import importlib.util
import io
import json
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/fluxer-instance-pages"
SPEC = importlib.util.spec_from_file_location("build_pages", SKILL / "scripts/build_pages.py")
pages = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pages)


def filled(**changes):
    site = json.loads((SKILL / "assets/site.example.json").read_text())
    site["instance"]["about"] = "A chat for the people of Example Street."
    site["operator"].update(name="Sam Example", address="1 Example Street, 1000 AA Example", country="the Netherlands")
    site["contact"].update({k: f"{k}@example.com" for k in ("support", "privacy", "abuse", "legal", "security")})
    site["law"].update(governing="Dutch", authority_name="Autoriteit Persoonsgegevens", authority_url="https://autoriteitpersoonsgegevens.nl")
    site["hosting"].update(provider="Example Hosting", country="Germany")
    site["retention"]["server_log_days"] = 30
    for path, value in changes.items():
        section, key = path.split("__")
        site[section][key] = value
    return site


class Balanced(HTMLParser):
    VOID = {"meta", "link", "br", "img", "hr"}

    def __init__(self):
        super().__init__()
        self.stack, self.links = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)
        if tag == "a":
            self.links.append(dict(attrs)["href"])

    def handle_endtag(self, tag):
        assert self.stack and self.stack.pop() == tag, f"unbalanced {tag}"


class RenderTest(unittest.TestCase):
    def build(self, site):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        out = Path(folder.name)
        pages.build(site, out)
        return out

    def text(self, out, name):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<style>.*?</style>", "", (out / name / "index.html").read_text())))

    def test_every_page_is_balanced_and_links_resolve(self):
        on = {"features": {k: True for k, v in filled()["features"].items() if v is False}}
        for site in (filled(), {**filled(), "features": {**filled()["features"], **on["features"], "email_provider": "Mailer", "sso_provider": "Login"}}):
            for region in ("eu", "uk", "us", "other"):
                site = copy.deepcopy(site)
                site["law"]["region"] = region
                out = self.build(site)
                for file in out.rglob("*.html"):
                    parser = Balanced()
                    parser.feed(file.read_text())
                    self.assertEqual(parser.stack, [], file)
                    self.assertNotIn("{{", file.read_text())
                    for href in parser.links:
                        if not re.match(r"https?:|mailto:|#", href):
                            self.assertTrue((file.parent / href / "index.html").is_file(), f"{file}: {href}")

    def test_privacy_only_names_services_in_use(self):
        off, on = self.text(self.build(filled()), "privacy"), self.text(self.build(filled(features__gif_search=True, features__push_relay=True)), "privacy")
        for name in ("Klipy", "Stripe", "Bluesky", "MalwareBazaar"):
            self.assertNotIn(name, off)
        self.assertIn("Klipy", on)
        self.assertIn("Apple and Google", on)
        self.assertIn("not end-to-end encrypted", off)

    def test_retention_wording_follows_settings(self):
        self.assertIn("As long as the session exists", self.text(self.build(filled()), "privacy"))
        self.assertIn("30 days after the session was last used", self.text(self.build(filled(retention__session_ip_days=30)), "privacy"))

    def test_values_cannot_inject_markup(self):
        out = self.build(filled(operator__name="<script>x</script> | [a](javascript:x)"))
        for file in out.rglob("*.html"):
            self.assertNotIn("<script>x", file.read_text())
            self.assertNotIn('href="javascript', file.read_text())

    def test_draft_notice_until_reviewed(self):
        self.assertIn("Draft", self.text(self.build(filled()), "terms"))
        self.assertNotIn("Draft", self.text(self.build({**filled(), "reviewed": True}), "terms"))

    def test_security_txt_has_required_fields(self):
        text = (self.build(filled()) / ".well-known/security.txt").read_text()
        self.assertIn("Contact: mailto:security@example.com", text)
        self.assertRegex(text, r"Expires: \d{4}-\d\d-\d\dT")


class CheckTest(unittest.TestCase):
    def test_example_file_lists_what_is_missing(self):
        missing = " ".join(pages.missing(json.loads((SKILL / "assets/site.example.json").read_text())))
        for key in ("operator.name", "contact.privacy", "hosting.provider", "retention.server_log_days"):
            self.assertIn(key, missing)
        self.assertEqual(pages.missing(filled()), [])

    def test_build_refuses_missing_facts(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(pages.PageError, "operator.name"):
            pages.build(filled(operator__name=""), Path(folder))

    def test_warnings(self):
        text = " ".join(pages.warnings(filled(rules__minimum_age=12, operator__address="", instance__name="Fluxer")))
        for word in ("minimum_age", "address", "name"):
            self.assertIn(word, text)

    def test_live_differences(self):
        document = {"app_public": {"branding": {"product_name": "Other"}, "legal": {}}, "features": {"emails_enabled": True, "stripe_enabled": False, "account_deletion_grace_period_hours": 48}, "services": {"gif_enabled": True}, "push": {"external_relay_url": "https://push.fluxer.com"}, "sso": {"enabled": False}}
        text = " ".join(pages.compare(filled(), document))
        for word in ("gif_search", "push_relay", "email_provider", "deletion_grace_days", "instance.name"):
            self.assertIn(word, text)
        self.assertNotIn("payments", text)

    def test_from_discovery_prefills(self):
        document = {"app_public": {"branding": {"product_name": "Other", "theme_color": "#112233", "status_page_url": "https://s.example"}}, "features": {"voice_enabled": False, "account_deletion_grace_period_hours": 48}, "services": {"gif_enabled": True, "youtube_enabled": True}, "registration": {"mode": "approval"}}
        site = pages.prefill(json.loads((SKILL / "assets/site.example.json").read_text()), document, "https://chat.other")
        self.assertEqual((site["instance"]["name"], site["instance"]["url"], site["instance"]["signup"], site["instance"]["status_url"]), ("Other", "https://chat.other", "approval", "https://s.example"))
        self.assertEqual((site["features"]["gif_search"], site["features"]["voice"], site["retention"]["deletion_grace_days"], site["theme_color"]), (True, False, 2, "#112233"))


class CliTest(unittest.TestCase):
    def test_flow(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            file, target = Path(folder) / "site.json", Path(folder) / "public"
            self.assertEqual(pages.main(["init", str(file)]), 0)
            self.assertEqual(pages.main(["init", str(file)]), 1, "must not overwrite")
            self.assertEqual(pages.main(["build", str(file), str(target)]), 1)
            file.write_text(json.dumps(filled()))
            self.assertEqual(pages.main(["check", str(file)]), 0)
            self.assertIn("within a month", out.getvalue())
            self.assertEqual(pages.main(["build", str(file), str(target)]), 0)
            self.assertTrue((target / "privacy/index.html").is_file())


if __name__ == "__main__":
    unittest.main()
