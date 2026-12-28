"""Checks that hold for the whole repository: manifests, skill headers, links and page facts."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))


def header(skill):
    text = (skill / "SKILL.md").read_text()
    block = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
    return dict(line.split(": ", 1) for line in block.splitlines()), text


class RepoTest(unittest.TestCase):
    def test_manifests(self):
        plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual(plugin["name"], market["plugins"][0]["name"])
        self.assertEqual(plugin["description"], market["plugins"][0]["description"])
        self.assertIn(f"## {plugin['version']}\n", (ROOT / "CHANGELOG.md").read_text())

    def test_skill_headers(self):
        self.assertEqual(len(SKILLS), 5)
        for skill in SKILLS:
            fields, text = header(skill)
            self.assertEqual(fields["name"], skill.name)
            self.assertTrue(fields["description"].startswith("Use when"), skill.name)
            self.assertLessEqual(len(fields["description"]), 1024)
            self.assertLess(len(text.splitlines()), 200, f"{skill.name} is too long, move details to references")

    def test_relative_links_stay_inside_and_exist(self):
        for file in [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md"), *(ROOT / "skills").rglob("*.md")]:
            if "templates" in file.parts:
                continue
            for target in re.findall(r"\]\((?!https?:|mailto:|#)([^)#\s]+)", file.read_text()):
                self.assertTrue((file.parent / target).exists(), f"{file.relative_to(ROOT)} links to {target}")
                if "skills" in file.parts:
                    skill = ROOT / "skills" / file.relative_to(ROOT / "skills").parts[0]
                    self.assertTrue((file.parent / target).resolve().is_relative_to(skill), f"{file} links outside its skill")

    def test_documented_commands_exist(self):
        for skill in SKILLS:
            for script in re.findall(r"python3 (scripts/\w+\.py)", header(skill)[1]):
                self.assertTrue((skill / script).is_file(), f"{skill.name}: {script}")

    def test_permission_numbers_in_the_bot_skill(self):
        known = json.loads((ROOT / "skills/fluxer-api/data/index.json").read_text())["permissions"]
        text = (ROOT / "skills/fluxer-bots/SKILL.md").read_text()
        rows = re.findall(r"(?m)^\| `([A-Z_]+)`[^|]*\| (\d+) \|$", text)
        self.assertGreater(len(rows), 5)
        for name, number in rows:
            self.assertEqual(int(number), 1 << known[name], name)
        self.assertEqual(68608, sum(1 << known[n] for n in ("VIEW_CHANNEL", "SEND_MESSAGES", "READ_MESSAGE_HISTORY")))

    def test_claims_about_the_index(self):
        index = json.loads((ROOT / "skills/fluxer-api/data/index.json").read_text())
        by_path = {(e["method"], e["path"]): e for e in index["endpoints"]}
        self.assertEqual(by_path["POST", "/v1/channels/{channel_id}/messages"]["rate"], {"limit": 20, "per": "10 seconds", "bucket": "channel:message:create::channel_id"})
        for row, limit in ((("PATCH", "/v1/webhooks/{webhook_id}/{token}/messages/{message_id}"), 30), (("GET", "/v1/webhooks/{webhook_id}/{token}"), 100)):
            self.assertEqual(by_path[row]["rate"]["limit"], limit)
        errors = set(index["errors"]) | set(index["field_errors"])
        for file in (ROOT / "skills").rglob("*.md"):
            if "webhooks" in str(file.parent) and "endpoints" not in file.parts:
                for code in re.findall(r"`((?:UNKNOWN|INVALID|WEBHOOK|CANNOT|FORUM|CONTENT|RATE)_[A-Z_]+)`", file.read_text()):
                    self.assertIn(code, errors, file.name)


if __name__ == "__main__":
    unittest.main()
