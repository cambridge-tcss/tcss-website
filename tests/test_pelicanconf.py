import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pelicanconf


class _Category:
    def __init__(self, slug: str) -> None:
        self.slug = slug
        self.name = slug

    def __str__(self) -> str:
        return self.name


def _make_article(
    slug: str,
    date: datetime | None,
    source_path: str,
    category: str = "events",
    related_events: list[str] | str | None = None,
) -> SimpleNamespace:
    relpath = source_path.removeprefix("content/")
    return SimpleNamespace(
        slug=slug,
        date=date,
        source_path=source_path,
        category=_Category(category),
        related_events=related_events,
        get_relative_source_path=lambda: relpath,
    )


class TestPelicanConf(unittest.TestCase):
    def test_oldest_article_keeps_original_slug(self) -> None:
        older = _make_article(
            "lab-tour", datetime(2026, 10, 1, tzinfo=UTC), "content/events/a.md"
        )
        newer = _make_article(
            "lab-tour", datetime(2026, 11, 20, tzinfo=UTC), "content/events/b.md"
        )

        # Pelican passes articles newest-first.
        generator = SimpleNamespace(articles=[newer, older])
        pelicanconf.deduplicate_article_slugs(generator)

        self.assertEqual(older.slug, "lab-tour")
        self.assertEqual(newer.slug, "lab-tour-1")

    def test_multiple_duplicates_and_existing_suffix_increment(self) -> None:
        first = _make_article(
            "lab-tour", datetime(2026, 10, 1, tzinfo=UTC), "content/events/a.md"
        )
        existing_suffixed = _make_article(
            "lab-tour-1", datetime(2026, 10, 15, tzinfo=UTC), "content/events/b.md"
        )
        third = _make_article(
            "lab-tour", datetime(2026, 11, 1, tzinfo=UTC), "content/events/c.md"
        )

        generator = SimpleNamespace(articles=[third, existing_suffixed, first])
        pelicanconf.deduplicate_article_slugs(generator)

        self.assertEqual(first.slug, "lab-tour")
        self.assertEqual(existing_suffixed.slug, "lab-tour-1")
        self.assertEqual(third.slug, "lab-tour-2")

    def test_slugs_are_scoped_per_category(self) -> None:
        event = _make_article(
            "lab-tour", datetime(2026, 10, 1, tzinfo=UTC), "content/events/a.md", "events"
        )
        blog = _make_article(
            "lab-tour", datetime(2026, 10, 5, tzinfo=UTC), "content/blog/b.md", "blog"
        )

        generator = SimpleNamespace(articles=[blog, event])
        pelicanconf.deduplicate_article_slugs(generator)

        self.assertEqual(event.slug, "lab-tour")
        self.assertEqual(blog.slug, "lab-tour")

    def test_handles_naive_aware_and_missing_dates(self) -> None:
        naive = _make_article("talk", datetime(2026, 10, 1), "content/events/a.md")
        aware = _make_article(
            "talk", datetime(2026, 10, 2, tzinfo=UTC), "content/events/b.md"
        )
        missing = _make_article("talk", None, "content/events/c.md")

        generator = SimpleNamespace(articles=[missing, aware, naive])
        pelicanconf.deduplicate_article_slugs(generator)

        self.assertEqual(naive.slug, "talk")
        self.assertEqual(aware.slug, "talk-1")
        self.assertEqual(missing.slug, "talk-2")

    def test_resolve_custom_fields(self) -> None:
        custom_instance = SimpleNamespace(
            eventtype="Other",
            eventtype_custom="Hackathon",
            location="Other",
            location_custom="The Eagle",
        )
        pelicanconf.resolve_custom_fields(custom_instance)
        self.assertEqual(custom_instance.eventtype, "Hackathon")
        self.assertEqual(custom_instance.location, "The Eagle")

        standard_instance = SimpleNamespace(
            eventtype="Talk",
            eventtype_custom="Ignored",
            location="Pfizer Lecture Theatre",
            location_custom="Ignored",
        )
        pelicanconf.resolve_custom_fields(standard_instance)
        self.assertEqual(standard_instance.eventtype, "Talk")
        self.assertEqual(standard_instance.location, "Pfizer Lecture Theatre")

        blank_location_instance = SimpleNamespace(
            eventtype="Tour",
            location="",
            location_custom="  The Eagle  ",
        )
        pelicanconf.resolve_custom_fields(blank_location_instance)
        self.assertEqual(blank_location_instance.location, "The Eagle")

        missing_both_instance = SimpleNamespace(
            eventtype="Social",
            location="Other",
            location_custom="   ",
        )
        pelicanconf.resolve_custom_fields(missing_both_instance)
        self.assertEqual(missing_both_instance.location, "")

        omitted_location_with_custom = SimpleNamespace(
            eventtype="Other",
            eventtype_custom=None,
            location_custom="Babbage Lecture Theatre",
        )
        pelicanconf.resolve_custom_fields(omitted_location_with_custom)
        self.assertEqual(omitted_location_with_custom.eventtype, "")
        self.assertEqual(
            omitted_location_with_custom.location, "Babbage Lecture Theatre"
        )

        non_event_instance = SimpleNamespace(title="About Us")
        pelicanconf.resolve_custom_fields(non_event_instance)
        self.assertFalse(hasattr(non_event_instance, "eventtype"))
        self.assertEqual(non_event_instance.location, "")

        whitespace_eventtype_instance = SimpleNamespace(
            eventtype="Other",
            eventtype_custom="   ",
            location="",
            location_custom="",
        )
        pelicanconf.resolve_custom_fields(whitespace_eventtype_instance)
        self.assertEqual(whitespace_eventtype_instance.eventtype, "")

        blank_author_instance = SimpleNamespace(
            author="",
            authors=[""],
        )
        pelicanconf.resolve_custom_fields(blank_author_instance)
        self.assertFalse(hasattr(blank_author_instance, "author"))
        self.assertEqual(blank_author_instance.authors, [])

        real_author_instance = SimpleNamespace(
            author="Jane Doe",
            authors=["Jane Doe"],
        )
        pelicanconf.resolve_custom_fields(real_author_instance)
        self.assertEqual(real_author_instance.author, "Jane Doe")
        self.assertEqual(real_author_instance.authors, ["Jane Doe"])

    def test_default_author_is_none(self) -> None:
        self.assertIsNone(pelicanconf.AUTHOR)

    def test_link_related_blogs_matches_single_and_multiple_events(self) -> None:
        event_a = _make_article(
            "wren-tour", datetime(2026, 11, 20, tzinfo=UTC), "content/events/wren.md"
        )
        event_b = _make_article(
            "carbon-talk", datetime(2026, 11, 6, tzinfo=UTC), "content/events/carbon.md"
        )
        event_unrelated = _make_article(
            "annual-dinner",
            datetime(2026, 11, 10, tzinfo=UTC),
            "content/events/dinner.md",
        )
        blog_older = _make_article(
            "recap-1",
            datetime(2026, 11, 21, tzinfo=UTC),
            "content/blog/recap-1.md",
            category="blog",
            related_events=["content/events/wren.md"],
        )
        blog_newer = _make_article(
            "recap-2",
            datetime(2026, 11, 25, tzinfo=UTC),
            "content/blog/recap-2.md",
            category="blog",
            related_events=["events/wren.md", "content/events/carbon.md"],
        )
        blog_unrelated = _make_article(
            "other-post",
            datetime(2026, 11, 26, tzinfo=UTC),
            "content/blog/other.md",
            category="blog",
            related_events=["content/events/nonexistent.md"],
        )
        blog_without_refs = _make_article(
            "plain-post",
            datetime(2026, 11, 27, tzinfo=UTC),
            "content/blog/plain.md",
            category="blog",
            related_events=None,
        )

        generator = SimpleNamespace(
            articles=[
                event_a,
                event_b,
                event_unrelated,
                blog_older,
                blog_newer,
                blog_unrelated,
                blog_without_refs,
            ]
        )
        pelicanconf.link_related_blogs(generator)

        self.assertEqual(event_a.related_blogs, [blog_newer, blog_older])
        self.assertEqual(event_b.related_blogs, [blog_newer])
        self.assertEqual(event_unrelated.related_blogs, [])

    def test_link_related_blogs_handles_string_duplicates_and_slashes(self) -> None:
        event = _make_article(
            "wren-tour", datetime(2026, 11, 20, tzinfo=UTC), "content/events/wren.md"
        )
        blog_string_ref = _make_article(
            "recap-str",
            datetime(2026, 11, 22, tzinfo=UTC),
            "content/blog/recap-str.md",
            category="blog",
            related_events="/content/events/wren.md",
        )
        blog_dup_refs = _make_article(
            "recap-dup",
            datetime(2026, 11, 23, tzinfo=UTC),
            "content/blog/recap-dup.md",
            category="blog",
            related_events=["content\\events\\wren.md", "events/wren.md"],
        )

        generator = SimpleNamespace(articles=[event, blog_string_ref, blog_dup_refs])
        pelicanconf.link_related_blogs(generator)

        self.assertEqual(event.related_blogs, [blog_dup_refs, blog_string_ref])

    def test_add_event_status_sets_upcoming_and_today_flags(self) -> None:
        fixed_now = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
        past_event = _make_article(
            "past", fixed_now - timedelta(days=1), "content/events/past.md"
        )
        today_event_naive = _make_article(
            "today", datetime(2026, 11, 20, 0, 0), "content/events/today.md"
        )
        future_event = _make_article(
            "future", fixed_now + timedelta(days=2), "content/events/future.md"
        )
        dateless_event = _make_article("nodate", None, "content/events/nodate.md")
        blog_post = _make_article(
            "blog", fixed_now, "content/blog/post.md", category="blog"
        )

        generator = SimpleNamespace(
            articles=[
                past_event,
                today_event_naive,
                future_event,
                dateless_event,
                blog_post,
            ]
        )

        with patch.object(pelicanconf, "datetime", wraps=datetime) as mock_dt:
            mock_dt.now.return_value = fixed_now
            pelicanconf.add_event_status(generator)

        self.assertFalse(past_event.isupcoming)
        self.assertFalse(past_event.istoday)

        self.assertTrue(today_event_naive.isupcoming)
        self.assertTrue(today_event_naive.istoday)

        self.assertTrue(future_event.isupcoming)
        self.assertFalse(future_event.istoday)

        self.assertFalse(dateless_event.isupcoming)
        self.assertFalse(dateless_event.istoday)

        self.assertFalse(hasattr(blog_post, "isupcoming"))
        self.assertFalse(hasattr(blog_post, "istoday"))

    def test_load_sponsors_normalizes_paths_and_validates(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            sponsors_path = Path(tmpdir) / "sponsors.json"
            sponsors_path.write_text("[]", encoding="utf-8")
            self.assertEqual(pelicanconf.load_sponsors(sponsors_path), [])

            sponsors_path.write_text(
                json.dumps(
                    [
                        {
                            "name": "  Jane Street  ",
                            "logo": "  /static/sponsor_logos/jane_street.png  ",
                            "url": "  https://www.janestreet.com/  ",
                        },
                        {
                            "name": "No URL Sponsor",
                            "logo": "static/sponsor_logos/other.png",
                            "url": None,
                        },
                        {"name": "   ", "logo": "/ignored.png", "url": ""},
                    ]
                ),
                encoding="utf-8",
            )
            loaded = pelicanconf.load_sponsors(sponsors_path)
            self.assertEqual(
                loaded,
                [
                    {
                        "name": "Jane Street",
                        "logo": "static/sponsor_logos/jane_street.png",
                        "url": "https://www.janestreet.com/",
                    },
                    {
                        "name": "No URL Sponsor",
                        "logo": "static/sponsor_logos/other.png",
                        "url": "",
                    },
                ],
            )

            for invalid_type_payload in ({"not": "a list"}, ["not-an-object"]):
                sponsors_path.write_text(
                    json.dumps(invalid_type_payload), encoding="utf-8"
                )
                with self.assertRaises(TypeError):
                    pelicanconf.load_sponsors(sponsors_path)

            sponsors_path.write_text(
                json.dumps([{"name": "Broken", "logo": "   ", "url": ""}]),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                pelicanconf.load_sponsors(sponsors_path)

    def test_load_social_links_normalizes_paths_and_validates(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            social_path = Path(tmpdir) / "social_links.json"
            social_path.write_text("[]", encoding="utf-8")
            self.assertEqual(pelicanconf.load_social_links(social_path), [])

            social_path.write_text(
                json.dumps(
                    [
                        {
                            "name": "  Instagram  ",
                            "icon": "  /static/social_logos/Instagram_Glyph_White.svg  ",
                            "url": "  https://www.instagram.com/trinscisoc/  ",
                        },
                        {"name": "   ", "icon": "/ignored.svg", "url": "https://x.com"},
                    ]
                ),
                encoding="utf-8",
            )
            loaded = pelicanconf.load_social_links(social_path)
            self.assertEqual(
                loaded,
                [
                    {
                        "name": "Instagram",
                        "icon": "static/social_logos/Instagram_Glyph_White.svg",
                        "url": "https://www.instagram.com/trinscisoc/",
                    }
                ],
            )

            for invalid_type_payload in ({"not": "a list"}, ["not-an-object"]):
                social_path.write_text(
                    json.dumps(invalid_type_payload), encoding="utf-8"
                )
                with self.assertRaises(TypeError):
                    pelicanconf.load_social_links(social_path)

            for invalid_value_payload in (
                [{"name": "Broken", "icon": "/a.svg", "url": "   "}],
                [{"name": "Broken", "icon": "   ", "url": "https://example.com"}],
            ):
                social_path.write_text(
                    json.dumps(invalid_value_payload), encoding="utf-8"
                )
                with self.assertRaises(ValueError):
                    pelicanconf.load_social_links(social_path)

    def test_live_sponsors_and_social_links_assets_exist(self) -> None:
        for sponsor in pelicanconf.SPONSORS:
            self.assertFalse(sponsor["logo"].startswith("/"))
            self.assertTrue((Path("content") / sponsor["logo"]).is_file(), sponsor["logo"])

        for social_link in pelicanconf.SOCIAL_LINKS:
            self.assertFalse(social_link["icon"].startswith("/"))
            self.assertTrue(
                (Path("content") / social_link["icon"]).is_file(), social_link["icon"]
            )

    def test_current_year_is_integer(self) -> None:
        self.assertIsInstance(pelicanconf.CURRENT_YEAR, int)
        self.assertGreaterEqual(pelicanconf.CURRENT_YEAR, 2026)

    def test_extract_google_maps_embed_url(self) -> None:
        iframe_html = (
            '<iframe src="https://www.google.com/maps/embed?pb=!1m18!1m12&amp;t=k" '
            'width="600" height="450" style="border:0;" allowfullscreen="" '
            'loading="lazy"></iframe>'
        )
        self.assertEqual(
            pelicanconf.extract_google_maps_embed_url(iframe_html),
            "https://www.google.com/maps/embed?pb=!1m18!1m12&t=k",
        )

        single_quote_iframe = (
            "<IFRAME SRC='https://www.google.co.uk/maps/d/embed?mid=abc123'></IFRAME>"
        )
        self.assertEqual(
            pelicanconf.extract_google_maps_embed_url(single_quote_iframe),
            "https://www.google.co.uk/maps/d/embed?mid=abc123",
        )

        direct_embed = (
            "https://maps.google.com/maps?q=Department+of+Chemistry&output=embed"
        )
        self.assertEqual(
            pelicanconf.extract_google_maps_embed_url(direct_embed),
            direct_embed,
        )

        for invalid in (
            None,
            "",
            "   ",
            "TBD",
            "<p>No map here</p>",
            '<iframe src="http://www.google.com/maps/embed?pb=123"></iframe>',
            '<iframe src="https://evil.example.com/maps/embed?pb=123"></iframe>',
            '<iframe src="javascript:alert(1)"></iframe>',
            "https://www.google.com/maps/place/Trinity+College+Cambridge",
            "https://maps.app.goo.gl/abcdef",
        ):
            self.assertEqual(pelicanconf.extract_google_maps_embed_url(invalid), "")

        guide_with_iframe = SimpleNamespace(map_embed=iframe_html)
        pelicanconf.resolve_custom_fields(guide_with_iframe)
        self.assertEqual(
            guide_with_iframe.map_embed,
            "https://www.google.com/maps/embed?pb=!1m18!1m12&t=k",
        )

        guide_with_junk = SimpleNamespace(map_embed="https://maps.app.goo.gl/abcdef")
        pelicanconf.resolve_custom_fields(guide_with_junk)
        self.assertEqual(guide_with_junk.map_embed, "")


if __name__ == "__main__":
    unittest.main()
