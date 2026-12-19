import unittest
from datetime import UTC, datetime
from types import SimpleNamespace

import pelicanconf


def _make_article(
    slug: str,
    date: datetime | None,
    source_path: str,
    category: str = "events",
) -> SimpleNamespace:
    return SimpleNamespace(
        slug=slug,
        date=date,
        source_path=source_path,
        category=SimpleNamespace(slug=category),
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


if __name__ == "__main__":
    unittest.main()
