# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
import datetime as dt
import json
import unittest
from unittest import mock

from _helpers import TempWorkspace
from igautopilot.automation import scheduler
from igautopilot.content import calendar as cal
from igautopilot.content import captions
from igautopilot.create import designs, ideas
from igautopilot.create.prepare import prepare
from igautopilot.research import viral

QUIET = lambda m="": None  # noqa: E731


class FakeClient:
    def __init__(self):
        self.posted = []

    def post_reel(self, path, caption=None, share_to_feed=True, log=print):
        self.posted.append(("reel", path, caption))
        return f"m{len(self.posted)}"

    def post_story(self, path, log=print):
        self.posted.append(("story", path, None))
        return f"m{len(self.posted)}"


def _cfg(ws, reels=("13:30", "20:30"), stories=()):
    cfg = ws.config()
    cfg["schedule"].update({"reels": list(reels), "stories": list(stories), "reminders": {},
                            "weekly_analysis": {}, "sync_every_hours": 0})
    cfg["workflow"]["prepare_at"] = "23:59"
    cfg["caption"]["mode"] = "template"
    return cfg


class Prepare(unittest.TestCase):
    def test_backlog_fills_tomorrow_with_captions(self):
        with TempWorkspace() as ws:
            for n in ("01_a.mp4", "02_b.mp4", "03_c.mp4"):
                (ws.paths.backlog / "reels" / n).write_bytes(b"x")
            (ws.paths.backlog / "reels" / "01_a.txt").write_text("My caption")
            cfg = _cfg(ws)
            day = dt.date(2026, 1, 6)
            data, summary = prepare(cfg, day, log=QUIET)
            files = [i["file"] for i in data["items"]]
            self.assertEqual(summary["backlog"], 2)
            self.assertEqual(files, ["13-30_reel_01-a.mp4", "20-30_reel_02-b.mp4"])
            self.assertEqual((ws.paths.day(day) / "13-30_reel_01-a.txt").read_text().strip(), "My caption")
            self.assertTrue((ws.paths.day(day) / "20-30_reel_02-b.txt").exists())   # caption written now
            self.assertTrue((ws.paths.backlog / "reels" / "03_c.mp4").exists())     # left for later

    def test_dropped_file_is_registered_and_approved(self):
        with TempWorkspace() as ws:
            cfg = _cfg(ws)
            day = dt.date(2026, 1, 6)
            ws.paths.day(day).mkdir(parents=True)
            (ws.paths.day(day) / "my-video.mp4").write_bytes(b"x")
            data = cal.load_day(cfg, day)
            self.assertEqual(data["items"][0]["status"], "approved")
            self.assertEqual(data["items"][0]["slot"], "13:30")

    def test_empty_slots_are_reported_then_replaced(self):
        with TempWorkspace() as ws:
            cfg = _cfg(ws)
            day = dt.date(2026, 1, 6)
            _, summary = prepare(cfg, day, log=QUIET)
            self.assertEqual(summary["empty"], 2)
            (ws.paths.day(day) / "late.mp4").write_bytes(b"x")
            data = cal.load_day(cfg, day)
            real = [i for i in data["items"] if not i["id"].startswith("empty-")]
            self.assertEqual(len(real), 1)
            self.assertEqual(len(data["items"]), 2)


class Posting(unittest.TestCase):
    def setUp(self):
        mock.patch.object(scheduler, "notify").start()
        self.addCleanup(mock.patch.stopall)

    def _today(self, ws, cfg, status="approved"):
        day = dt.date(2026, 1, 5)
        data = cal.load_day(cfg, day)
        for n in ("a", "b"):
            f = ws.root / f"{n}.mp4"
            f.write_bytes(b"x")
            cal.add_item(cfg, data, "reel", f, title=n, status=status, source="test", caption=f"cap {n}")
        cal.save_day(cfg, data)
        return day

    def test_posts_due_approved_item_once_and_archives(self):
        with TempWorkspace() as ws:
            cfg, client, state = _cfg(ws), FakeClient(), {}
            day = self._today(ws, cfg)
            now = dt.datetime.combine(day, dt.time(14, 0))
            scheduler.tick(cfg, state, lambda: client, QUIET, now=now)
            scheduler.tick(cfg, state, lambda: client, QUIET, now=now + dt.timedelta(minutes=15))
            self.assertEqual(len(client.posted), 1)
            self.assertEqual(client.posted[0][2], "cap a")
            self.assertTrue((ws.paths.published / str(day) / "13-30_reel_a.mp4").exists())
            rec = json.loads(ws.paths.records.read_text().splitlines()[0])
            self.assertEqual(rec["media_id"], "m1")

    def test_drafts_wait_for_approval(self):
        with TempWorkspace() as ws:
            cfg, client, state = _cfg(ws), FakeClient(), {}
            day = self._today(ws, cfg, status="draft")
            now = dt.datetime.combine(day, dt.time(14, 0))
            scheduler.tick(cfg, state, lambda: client, QUIET, now=now)
            self.assertEqual(client.posted, [])
            cal.set_status(cfg, day, "all", "approved")
            scheduler.tick(cfg, state, lambda: client, QUIET, now=now + dt.timedelta(minutes=15))
            self.assertEqual(len(client.posted), 1)

    def test_gap_between_caught_up_slots(self):
        with TempWorkspace() as ws:
            cfg, client, state = _cfg(ws), FakeClient(), {}
            day = self._today(ws, cfg)
            now = dt.datetime.combine(day, dt.time(21, 0))
            scheduler.tick(cfg, state, lambda: client, QUIET, now=now)
            scheduler.tick(cfg, state, lambda: client, QUIET, now=now + dt.timedelta(minutes=15))
            self.assertEqual(len(client.posted), 1)

    def test_quiet_hours_and_pause(self):
        with TempWorkspace() as ws:
            cfg, client = _cfg(ws), FakeClient()
            day = self._today(ws, cfg)
            scheduler.tick(cfg, {}, lambda: client, QUIET, now=dt.datetime.combine(day, dt.time(23, 30)))
            self.assertEqual(client.posted, [])
            cfg["schedule"]["paused"] = True
            scheduler.tick(cfg, {}, lambda: client, QUIET, now=dt.datetime.combine(day, dt.time(14, 0)))
            self.assertEqual(client.posted, [])

    def test_unprepared_today_is_prepared_from_backlog(self):
        with TempWorkspace() as ws:
            cfg, client = _cfg(ws), FakeClient()
            (ws.paths.backlog / "reels" / "01_x.mp4").write_bytes(b"x")
            day = dt.date.today()
            scheduler.tick(cfg, {}, lambda: client, QUIET,
                           now=dt.datetime.combine(day, dt.time(14, 0)))
            self.assertEqual(len(client.posted), 1)


class Research(unittest.TestCase):
    def test_hook_patterns(self):
        self.assertEqual(viral.hook_pattern("5 mistakes every shop makes"), "number list")
        self.assertEqual(viral.hook_pattern("Stop doing this with your invoices"), "mistake / warning")
        self.assertEqual(viral.hook_pattern("Why is nobody talking about this?"), "question")
        self.assertEqual(viral.hook_pattern("How to build a habit in 2 minutes a day"), "how-to")
        self.assertEqual(viral.hook_pattern("Why do you quit habits on day 4?"), "question")

    def test_inbox_outliers_and_swipe_file(self):
        with TempWorkspace() as ws:
            ws.paths.research_inbox.write_text(
                "url,account,format,views,likes,comments,first_line,notes\n"
                "https://x/1,a,reel,\"100,000\",,,5 mistakes shops make,\n"
                "https://x/2,b,reel,10000,,,just a day,\n"
                "https://x/3,c,reel,9000,,,another day,\n")
            cfg = ws.config()
            md = viral.run(None, cfg, log=QUIET)
            r = viral.latest(cfg)
            self.assertEqual(r["viral"][0]["permalink"], "https://x/1")
            self.assertEqual(r["hooks"], {"number list": 1})
            self.assertIn("number list", md.read_text())


class IdeasAndDesigns(unittest.TestCase):
    IDEA = {"id": "t-01", "status": "new", "format": "carousel", "pattern": "number list",
            "title": "Three tips", "hook": "3 tips for <shops>", "points": ["One: detail", "Two", "Three"],
            "cta": "Save this", "caption": "Line one\n\n#a"}

    def test_card_round_trip_and_status(self):
        with TempWorkspace() as ws:
            path = ideas.write_card(ws.paths.ideas, dict(self.IDEA))
            card = ideas.read_card(path)
            self.assertEqual(card["points"], ["One: detail", "Two", "Three"])
            self.assertEqual(card["hook"], "3 tips for <shops>")
            ideas.set_status(path, "approved")
            self.assertEqual(ideas.read_card(path)["status"], "approved")
            self.assertEqual(len(ideas.all_cards(ws.config(), ("approved",))), 1)   # _TEMPLATE.md ignored

    def test_blank_ideas_without_api_key(self):
        with TempWorkspace() as ws:
            written = ideas.generate(ws.config(), count=3, formats=["text-reel"], log=QUIET)
            self.assertEqual(len(written), 3)
            self.assertEqual(ideas.read_card(written[0])["format"], "text-reel")

    def test_designs_escape_text(self):
        with TempWorkspace() as ws:
            cfg = ws.config()
            folder, kind = designs.build(cfg, dict(self.IDEA))
            page = (folder / "index.html").read_text()
            self.assertIn("&lt;shops&gt;", page)
            self.assertEqual(page.count('class="slide'), 5)
            reel = dict(self.IDEA, format="text-reel", id="t-02")
            folder, kind = designs.build(cfg, reel)
            self.assertIn("window.DUR", (folder / "index.html").read_text())
            self.assertEqual(designs.build(cfg, dict(self.IDEA, format="own-video"))[0], None)


class Captions(unittest.TestCase):
    def test_title_from_calendar_name(self):
        with TempWorkspace() as ws:
            cfg = ws.config()
            cfg["caption"].update(mode="template", hashtags=["a", "#b"])
            self.assertEqual(captions.caption_for(cfg, ws.root / "13-30_reel_three-quick-tips.mp4"),
                             "Three quick tips\n\n#a #b")

    def test_limits(self):
        self.assertEqual(captions.cap_hashtags("x #1 #2 #3 #4 #5 #6 #7", 5).count("#"), 5)
        warns = captions.caption_warnings("see https://example.com — now")
        self.assertTrue(any("URL" in w for w in warns) and any("em dash" in w for w in warns))


class Dashboard(unittest.TestCase):
    def test_collect_and_export(self):
        from igautopilot.dashboard.data import collect, export_html
        with TempWorkspace() as ws:
            cfg = ws.config()
            data = collect(cfg)
            ids = [s["id"] for s in data["sections"]]
            for sid in ("overview", "pipeline", "calendar", "ideas", "research", "growth", "logs"):
                self.assertIn(sid, ids)
            self.assertIn("custom-my-notes", ids)                      # from config.json
            self.assertFalse([s for s in data["sections"] if "failed" in json.dumps(s["data"])[:200]])
            html = export_html(cfg).read_text()
            self.assertIn('"sections"', html)
            self.assertNotIn("/*__DATA__*/null", html)

    def test_custom_code_section(self):
        from igautopilot.dashboard import sections
        from igautopilot.dashboard.data import collect

        @sections.section("hello", "Hello", order=1)
        def hello(ctx):
            return "stats", {"items": [{"label": "x", "value": 1}]}
        try:
            with TempWorkspace() as ws:
                self.assertEqual(collect(ws.config())["sections"][0]["id"], "hello")
        finally:
            sections.REGISTRY[:] = [s for s in sections.REGISTRY if s["id"] != "hello"]


if __name__ == "__main__":
    unittest.main()
