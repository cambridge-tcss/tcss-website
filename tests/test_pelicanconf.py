import unittest
from datetime import UTC, datetime
from types import SimpleNamespace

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


if __name__ == "__main__":
    unittest.main()
