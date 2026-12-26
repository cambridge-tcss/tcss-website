import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

from pelican import Pelican
from pelican.settings import read_settings


class _TemplateContractParser(HTMLParser):
    """Collect DOM elements needed to verify the dynamic-dates.js HTML contract."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.year_spans: list[str] = []
        self.scripts: list[tuple[str, bool]] = []
        self.event_lists: list[dict] = []

        self._in_year_span = False
        self._year_buf: list[str] = []
        self._current_list: dict | None = None
        self._list_depth = 0
        self._current_card: dict | None = None
        self._card_depth = 0
        self._in_today_badge = False
        self._in_notice = False
        self._in_card_title = False
        self._card_title_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        classes = set((attr_map.get("class") or "").split())

        if tag == "span" and "data-current-year" in attr_map:
            self._in_year_span = True
            self._year_buf = []

        if tag == "script" and attr_map.get("src"):
            self.scripts.append((attr_map["src"] or "", "defer" in attr_map))

        if tag == "div" and "event-list" in classes:
            self._current_list = {
                "classes": classes,
                "max_past": attr_map.get("data-max-past"),
                "cards": [],
                "notices": [],
            }
            self._list_depth = 1
            return

        if self._current_list is not None:
            self._list_depth += 1

            if tag == "article" and "event-card" in classes:
                self._current_card = {
                    "classes": classes,
                    "hidden": "hidden" in attr_map,
                    "event_date": attr_map.get("data-event-date"),
                    "today_badge": None,
                    "title": "",
                }
                self._card_depth = 1
                return

            if self._current_card is not None:
                self._card_depth += 1
                if tag == "h3" and "event-today-badge" in classes:
                    self._current_card["today_badge"] = {"hidden": "hidden" in attr_map}
                    self._in_today_badge = True
                elif tag == "h3":
                    self._in_card_title = True
                    self._card_title_buf = []

            if tag == "p" and "no-posts-notice" in classes:
                self._current_list["notices"].append({"hidden": "hidden" in attr_map})
                self._in_notice = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "span" and self._in_year_span:
            self.year_spans.append("".join(self._year_buf).strip())
            self._in_year_span = False

        if self._current_card is not None:
            if tag == "h3" and self._in_today_badge:
                self._in_today_badge = False
            elif tag == "h3" and self._in_card_title:
                self._current_card["title"] = " ".join(
                    "".join(self._card_title_buf).split()
                )
                self._in_card_title = False

            self._card_depth -= 1
            if self._card_depth == 0:
                self._current_list["cards"].append(self._current_card)
                self._current_card = None

        if self._in_notice and tag == "p":
            self._in_notice = False

        if self._current_list is not None:
            self._list_depth -= 1
            if self._list_depth == 0:
                self.event_lists.append(self._current_list)
                self._current_list = None

    def handle_data(self, data: str) -> None:
        if self._in_year_span:
            self._year_buf.append(data)
        if self._in_card_title:
            self._card_title_buf.append(data)


def _parse_html(path: Path) -> _TemplateContractParser:
    parser = _TemplateContractParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return parser


def _write_event(
    events_dir: Path, filename: str, title: str, event_date, status: str = "published"
) -> None:
    events_dir.mkdir(parents=True, exist_ok=True)
    (events_dir / filename).write_text(
        f"---\n"
        f"title: {title}\n"
        f"status: {status}\n"
        f"date: {event_date.isoformat()}\n"
        f"eventtype: Talk\n"
        f"---\n"
        f"Body for {title}.\n",
        encoding="utf-8",
    )


def _build_synthetic_site(events: list[tuple[str, str, object, str]]) -> tuple[Path, tempfile.TemporaryDirectory]:
    tmpdir = tempfile.TemporaryDirectory()
    root = Path(tmpdir.name)
    content_dir = root / "content"
    output_dir = root / "output"
    pages_dir = content_dir / "pages"
    events_dir = content_dir / "events"
    pages_dir.mkdir(parents=True, exist_ok=True)
    events_dir.mkdir(parents=True, exist_ok=True)

    (pages_dir / "events.md").write_text(
        "---\n"
        "title: Events\n"
        "status: published\n"
        "template: event_index\n"
        "url: events/\n"
        "save_as: events/index.html\n"
        "---\n",
        encoding="utf-8",
    )

    for filename, title, event_date, status in events:
        _write_event(events_dir, filename, title, event_date, status=status)

    settings = read_settings(
        "pelicanconf.py",
        override={
            "PATH": str(content_dir),
            "OUTPUT_PATH": str(output_dir),
            "STATIC_PATHS": [],
            "EXTRA_PATH_METADATA": {},
            "PLUGINS": ["yaml_metadata"],
            "CACHE_CONTENT": False,
            "LOAD_CONTENT_CACHE": False,
        },
    )
    Pelican(settings).run()
    return output_dir, tmpdir


class TestDynamicDatesContract(unittest.TestCase):
    def test_populated_build_preserves_js_contract_and_no_js_defaults(self) -> None:
        london_today = datetime.now(ZoneInfo("Europe/London")).date()
        events = [
            (f"past-{i}.md", f"Past Event {i}", london_today - timedelta(days=i), "published")
            for i in range(1, 7)
        ] + [
            ("today.md", "Today Event", london_today, "published"),
            ("future-1.md", "Future Event 1", london_today + timedelta(days=1), "published"),
            ("future-2.md", "Future Event 2", london_today + timedelta(days=5), "published"),
            ("draft.md", "Draft Event", london_today + timedelta(days=2), "draft"),
        ]

        output_dir, tmpdir = _build_synthetic_site(events)
        self.addCleanup(tmpdir.cleanup)

        self.assertTrue((output_dir / "theme" / "js" / "dynamic-dates.js").is_file())

        index = _parse_html(output_dir / "index.html")
        events_page = _parse_html(output_dir / "events" / "index.html")

        for page in (index, events_page):
            self.assertEqual(page.year_spans, [str(london_today.year)])
            script_srcs = [src for src, _ in page.scripts]
            dynamic_idx = next(
                i for i, src in enumerate(script_srcs) if src.endswith("theme/js/dynamic-dates.js")
            )
            anim_idx = next(
                i for i, src in enumerate(script_srcs) if src.endswith("theme/js/event-card-animation.js")
            )
            self.assertLess(dynamic_idx, anim_idx)
            self.assertTrue(page.scripts[dynamic_idx][1])

        # index.html upcoming list
        self.assertEqual(len(index.event_lists), 1)
        idx_upcoming = index.event_lists[0]
        self.assertIn("event-list--upcoming", idx_upcoming["classes"])
        self.assertEqual(len(idx_upcoming["cards"]), 3)
        self.assertEqual(
            [c["event_date"] for c in idx_upcoming["cards"]],
            [
                london_today.isoformat(),
                (london_today + timedelta(days=1)).isoformat(),
                (london_today + timedelta(days=5)).isoformat(),
            ],
        )
        today_card, future_1, future_2 = idx_upcoming["cards"]
        self.assertIn("event-card--istoday", today_card["classes"])
        self.assertEqual(today_card["today_badge"], {"hidden": False})
        for future_card in (future_1, future_2):
            self.assertNotIn("event-card--istoday", future_card["classes"])
            self.assertEqual(future_card["today_badge"], {"hidden": True})
        self.assertEqual(idx_upcoming["notices"], [{"hidden": True}])

        # events/index.html upcoming and archive lists
        self.assertEqual(len(events_page.event_lists), 2)
        ev_upcoming, ev_archive = events_page.event_lists
        self.assertIn("event-list--upcoming", ev_upcoming["classes"])
        self.assertEqual(len(ev_upcoming["cards"]), 3)
        for card in ev_upcoming["cards"]:
            self.assertIsNone(card["today_badge"])
            self.assertNotIn("event-card--istoday", card["classes"])
            self.assertFalse(card["hidden"])
        self.assertEqual(ev_upcoming["notices"], [{"hidden": True}])

        self.assertIn("event-list--archive", ev_archive["classes"])
        self.assertEqual(ev_archive["max_past"], "5")
        # 3 build-time upcoming events (hidden) + 5 newest build-time past events (visible); 6th oldest & draft excluded
        self.assertEqual(len(ev_archive["cards"]), 8)
        self.assertEqual(
            [c["hidden"] for c in ev_archive["cards"]],
            [True, True, True, False, False, False, False, False],
        )
        self.assertEqual(
            [c["event_date"] for c in ev_archive["cards"]],
            [
                (london_today + timedelta(days=5)).isoformat(),
                (london_today + timedelta(days=1)).isoformat(),
                london_today.isoformat(),
                (london_today - timedelta(days=1)).isoformat(),
                (london_today - timedelta(days=2)).isoformat(),
                (london_today - timedelta(days=3)).isoformat(),
                (london_today - timedelta(days=4)).isoformat(),
                (london_today - timedelta(days=5)).isoformat(),
            ],
        )
        self.assertEqual(ev_archive["notices"], [{"hidden": True}])

    def test_empty_events_render_visible_no_posts_notices(self) -> None:
        output_dir, tmpdir = _build_synthetic_site([])
        self.addCleanup(tmpdir.cleanup)

        index = _parse_html(output_dir / "index.html")
        events_page = _parse_html(output_dir / "events" / "index.html")

        self.assertEqual(index.event_lists[0]["cards"], [])
        self.assertEqual(index.event_lists[0]["notices"], [{"hidden": False}])

        self.assertEqual(events_page.event_lists[0]["cards"], [])
        self.assertEqual(events_page.event_lists[0]["notices"], [{"hidden": False}])
        self.assertEqual(events_page.event_lists[1]["cards"], [])
        self.assertEqual(events_page.event_lists[1]["notices"], [{"hidden": False}])

    def test_dynamic_dates_js_suite(self) -> None:
        node = shutil.which("node")
        if not node:
            if os.environ.get("CI"):
                self.fail("Node.js must be available in CI to run tests/test_dynamic_dates.mjs")
            self.skipTest("Node.js is not installed locally; JS unit tests run in CI")

        result = subprocess.run(
            [node, "--test", "tests/test_dynamic_dates.mjs"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"Node tests failed:\n{result.stdout}\n{result.stderr}",
        )
