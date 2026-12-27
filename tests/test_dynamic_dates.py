import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pelican import Pelican
from pelican.settings import read_settings

_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)


class _TemplateContractParser(HTMLParser):
    """Collect DOM elements needed to verify the dynamic-dates.js HTML contract."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.year_spans: list[str] = []
        self.scripts: list[tuple[str, bool]] = []
        self.event_lists: list[dict] = []

        self._year_depth: int = 0
        self._year_buf: list[str] = []
        self._current_list: dict | None = None
        self._list_depth = 0
        self._current_card: dict | None = None
        self._card_depth = 0
        self._badge_depth = 0
        self._notice_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        is_void = tag.lower() in _VOID_TAGS
        attr_map = dict(attrs)
        classes = set((attr_map.get("class") or "").split())

        if "data-current-year" in attr_map and not is_void:
            self._year_depth = 1
            self._year_buf = []
        elif self._year_depth > 0 and not is_void:
            self._year_depth += 1

        if tag.lower() == "script" and attr_map.get("src"):
            self.scripts.append((attr_map["src"] or "", "defer" in attr_map))

        if (
            "event-list--upcoming" in classes or "event-list--archive" in classes
        ) and not is_void:
            self._current_list = {
                "classes": classes,
                "max_past": attr_map.get("data-max-past"),
                "cards": [],
                "notices": [],
            }
            self._list_depth = 1
            return

        if self._current_list is not None:
            if not is_void:
                self._list_depth += 1

            if "event-card" in classes and not is_void:
                self._current_card = {
                    "classes": classes,
                    "hidden": "hidden" in attr_map,
                    "event_date": attr_map.get("data-event-date"),
                    "today_badge": None,
                }
                self._card_depth = 1
                return

            if self._current_card is not None:
                if not is_void:
                    self._card_depth += 1
                if "event-today-badge" in classes:
                    self._current_card["today_badge"] = {"hidden": "hidden" in attr_map}
                    if not is_void:
                        self._badge_depth = 1
                elif self._badge_depth > 0 and not is_void:
                    self._badge_depth += 1

            if "no-posts-notice" in classes:
                self._current_list["notices"].append({"hidden": "hidden" in attr_map})
                if not is_void:
                    self._notice_depth = 1
            elif self._notice_depth > 0 and not is_void:
                self._notice_depth += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag.lower() == "script" and attr_map.get("src"):
            self.scripts.append((attr_map["src"] or "", "defer" in attr_map))

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in _VOID_TAGS:
            return

        if self._year_depth > 0:
            self._year_depth -= 1
            if self._year_depth == 0:
                self.year_spans.append("".join(self._year_buf).strip())

        if self._badge_depth > 0:
            self._badge_depth -= 1

        if self._notice_depth > 0:
            self._notice_depth -= 1

        if self._current_card is not None:
            self._card_depth -= 1
            if self._card_depth == 0:
                self._current_list["cards"].append(self._current_card)
                self._current_card = None

        if self._current_list is not None:
            self._list_depth -= 1
            if self._list_depth == 0:
                self.event_lists.append(self._current_list)
                self._current_list = None

    def handle_data(self, data: str) -> None:
        if self._year_depth > 0:
            self._year_buf.append(data)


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


def _build_synthetic_site(
    events: list[tuple[str, str, object, str]],
) -> tuple[Path, tempfile.TemporaryDirectory]:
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
        num_past_events = 12
        events = [
            (
                f"past-{i}.md",
                f"Past Event {i}",
                london_today - timedelta(days=i),
                "published",
            )
            for i in range(1, num_past_events + 1)
        ] + [
            ("today.md", "Today Event", london_today, "published"),
            (
                "future-1.md",
                "Future Event 1",
                london_today + timedelta(days=1),
                "published",
            ),
            (
                "future-2.md",
                "Future Event 2",
                london_today + timedelta(days=5),
                "published",
            ),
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
                i
                for i, src in enumerate(script_srcs)
                if urlsplit(src).path.endswith("theme/js/dynamic-dates.js")
            )
            self.assertTrue(page.scripts[dynamic_idx][1])
            anim_matches = [
                i
                for i, src in enumerate(script_srcs)
                if urlsplit(src).path.endswith("theme/js/event-card-animation.js")
            ]
            if anim_matches:
                self.assertLess(dynamic_idx, anim_matches[0])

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
        max_past = int(ev_archive["max_past"]) if ev_archive["max_past"] else 5
        self.assertGreater(max_past, 0)
        visible_past = min(num_past_events, max_past)
        self.assertEqual(len(ev_archive["cards"]), 3 + visible_past)
        self.assertEqual(
            [c["hidden"] for c in ev_archive["cards"]],
            [True, True, True] + [False] * visible_past,
        )
        self.assertEqual(
            [c["event_date"] for c in ev_archive["cards"]],
            [
                (london_today + timedelta(days=5)).isoformat(),
                (london_today + timedelta(days=1)).isoformat(),
                london_today.isoformat(),
                *[
                    (london_today - timedelta(days=i)).isoformat()
                    for i in range(1, visible_past + 1)
                ],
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
                self.fail(
                    "Node.js must be available in CI to run tests/test_dynamic_dates.mjs"
                )
            self.skipTest("Node.js is not installed locally; JS unit tests run in CI")

        result = subprocess.run(
            [node, "--test", "tests/test_dynamic_dates.mjs"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"Node tests failed:\n{result.stdout}\n{result.stderr}",
        )
