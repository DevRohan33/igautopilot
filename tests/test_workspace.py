# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
import unittest

from _helpers import TempWorkspace


class InitAndWhere(unittest.TestCase):
    def test_init_creates_pipeline(self):
        with TempWorkspace() as ws:
            p = ws.paths
            for path in (p.config, p.env, p.resources, p.media, p.research_inbox, p.ideas, p.designs,
                         p.renders, p.backlog / "reels", p.backlog / "stories", p.published,
                         p.analysis, p.drafts, p.data, p.logs, p.cache):
                self.assertTrue(path.exists(), path)
            self.assertTrue((p.resources / "product.md").exists())
            self.assertTrue((p.designs / "_shared" / "base.css").exists())
            self.assertEqual(p.env.stat().st_mode & 0o777, 0o600)

    def test_init_never_overwrites(self):
        with TempWorkspace() as ws:
            ws.paths.config.write_text('{"brand_name": "Mine"}')
            ws.run("init")
            self.assertEqual(ws.paths.config.read_text(), '{"brand_name": "Mine"}')

    def test_where_lists_every_stage(self):
        with TempWorkspace() as ws:
            code, out = ws.run("where")
            self.assertEqual(code, 0)
            for word in ("1 RESOURCES", "2 RESEARCH", "3 STUDIO", "4 CALENDAR", "5 PUBLISHED", "6 REPORTS"):
                self.assertIn(word, out)

    def test_logs_go_to_reports_logs(self):
        with TempWorkspace() as ws:
            ws.run("today")
            self.assertTrue(any(ws.paths.logs.glob("*.log")))


class Resources(unittest.TestCase):
    def test_placeholders_are_not_content(self):
        from igautopilot import resources
        with TempWorkspace() as ws:
            cfg = ws.config()
            self.assertEqual(resources.resource_text(cfg), "")
            (ws.paths.resources / "product.md").write_text("# Product\n\n" + "Real fact about the app. " * 12)
            self.assertIn("Real fact", resources.resource_text(cfg))
            states = dict((n, s) for n, s, _ in resources.status(cfg))
            self.assertEqual(states["product.md"], "done")
            self.assertEqual(states["audience.md"], "empty")

    def test_scan_skips_secrets(self):
        from igautopilot import resources
        with TempWorkspace() as ws:
            code = ws.root.parent / "code"
            (code / "docs").mkdir(parents=True)
            (code / "README.md").write_text("Public readme text")
            (code / "docs" / "pricing.md").write_text("Pricing doc")
            (code / ".env").write_text("SECRET=1")
            (code / "docs" / "secret-keys.md").write_text("do not read")
            ws.paths.access.write_text(f"## Folders\n- {code}\n")
            dest = resources.scan_access(ws.config(), log=lambda m="": None)
            text = dest.read_text()
            self.assertIn("Public readme text", text)
            self.assertIn("Pricing doc", text)
            self.assertNotIn("SECRET", text)
            self.assertNotIn("do not read", text)


if __name__ == "__main__":
    unittest.main()
