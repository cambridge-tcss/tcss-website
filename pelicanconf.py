import hashlib
import json
import re
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from pelican import signals

_GOOGLE_MAPS_HOST_RE = re.compile(
    r"^(?:(?:www|maps)\.)?google\.[a-z]{2,}(?:\.[a-z]{2,})?$"
)


class _IframeSrcParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.src: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "iframe" and self.src is None:
            for name, value in attrs:
                if name.lower() == "src" and value:
                    self.src = value.strip()
                    break


def extract_google_maps_embed_url(raw_value) -> str:
    """Extract and validate a Google Maps embed src URL from raw HTML or a URL."""
    raw = str(raw_value or "").strip()
    if not raw:
        return ""

    candidate = raw
    if "<" in raw:
        parser = _IframeSrcParser()
        parser.feed(raw)
        parser.close()
        if not parser.src:
            return ""
        candidate = parser.src

    parsed = urlparse(candidate)
    if parsed.scheme.lower() != "https":
        return ""

    hostname = (parsed.hostname or "").lower()
    if not _GOOGLE_MAPS_HOST_RE.match(hostname):
        return ""

    path = parsed.path or ""
    if path.startswith(("/maps/embed", "/maps/d/embed")):
        return candidate
    if path.rstrip("/") == "/maps" and parse_qs(parsed.query).get("output") == ["embed"]:
        return candidate

    return ""


def resolve_custom_fields(instance):
    raw_eventtype = getattr(instance, "eventtype", None)
    if raw_eventtype == "Other":
        instance.eventtype = str(
            getattr(instance, "eventtype_custom", "") or ""
        ).strip()
    elif raw_eventtype is not None:
        instance.eventtype = str(raw_eventtype).strip()

    raw_location = str(getattr(instance, "location", "") or "").strip()
    if not raw_location or raw_location == "Other":
        instance.location = str(getattr(instance, "location_custom", "") or "").strip()
    else:
        instance.location = raw_location

    author = getattr(instance, "author", None)
    if author is not None and not str(author).strip():
        delattr(instance, "author")
        if hasattr(instance, "authors"):
            instance.authors = []

    if getattr(instance, "map_embed", None) is not None:
        instance.map_embed = extract_google_maps_embed_url(instance.map_embed)


signals.content_object_init.connect(resolve_custom_fields)


def _normalize_media_path(raw_path):
    """Strip any leading slash so {{ SITEURL }}/{{ path }} works with relative URLs."""
    return str(raw_path or "").strip().lstrip("/")


def load_sponsors(sponsors_file=None):
    sponsors_file = (
        Path(sponsors_file)
        if sponsors_file
        else Path(__file__).parent / "data" / "sponsors.json"
    )
    entries = json.loads(sponsors_file.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise TypeError(f"{sponsors_file} must contain a JSON list of sponsors")

    sponsors = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise TypeError(
                f"Sponsor #{index} in {sponsors_file} must be a JSON object"
            )
        name = str(entry.get("name") or "").strip()
        if not name:
            continue

        logo = _normalize_media_path(entry.get("logo"))
        if not logo:
            raise ValueError(f"Missing logo for sponsor #{index} in {sponsors_file}")

        sponsors.append(
            {
                "name": name,
                "logo": logo,
                "url": str(entry.get("url") or "").strip(),
            }
        )

    return sponsors


def load_social_links(social_links_file=None):
    social_links_file = (
        Path(social_links_file)
        if social_links_file
        else Path(__file__).parent / "data" / "social_links.json"
    )
    entries = json.loads(social_links_file.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise TypeError(f"{social_links_file} must contain a JSON list of social links")

    social_links = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise TypeError(
                f"Social link #{index} in {social_links_file} must be a JSON object"
            )
        name = str(entry.get("name") or "").strip()
        if not name:
            continue

        url = str(entry.get("url") or "").strip()
        if not url:
            raise ValueError(
                f"Missing url for social link #{index} in {social_links_file}"
            )

        icon = _normalize_media_path(entry.get("icon"))
        if not icon:
            raise ValueError(
                f"Missing icon for social link #{index} in {social_links_file}"
            )

        social_links.append(
            {
                "name": name,
                "icon": icon,
                "url": url,
            }
        )

    return social_links


def load_theme_asset_hashes(theme_static_dir=None):
    """Map theme/static POSIX relative paths to short SHA-256 content hashes."""
    static_root = (
        Path(theme_static_dir)
        if theme_static_dir
        else Path(__file__).parent / "theme" / "static"
    )
    if not static_root.is_dir():
        return {}

    hashes = {}
    for path in sorted(static_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(static_root)
        if any(part.startswith(".") for part in rel.parts):
            continue
        hashes[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()[:10]
    return hashes


def add_event_status(generator):
    """Set build-time article.isupcoming and article.istoday defaults for crawlers/no-JS.

    theme/static/js/dynamic-dates.js updates these client-side in the browser.
    """
    now = datetime.now(UTC)

    for article in generator.articles:
        # 1. Guard clause: Ignore non-events
        if str(article.category).lower() != "events":
            continue

        # 2. Guard clause: Handle missing or invalid dates
        if not (hasattr(article, "date") and article.date):
            article.isupcoming = False
            article.istoday = False
            continue

        # 3. Ensure event date is timezone-aware for comparison
        event_date = article.date
        if event_date.tzinfo is None:
            event_date = event_date.replace(tzinfo=UTC)

        # Compare dates in the event's timezone so date-only events stay upcoming all day.
        today = now.astimezone(event_date.tzinfo).date()
        article.isupcoming = event_date.date() >= today
        article.istoday = event_date.date() == today


def _sort_key_for_slug_dedup(article):
    """Sort oldest-first by date, then source_path, so existing URLs stay stable."""
    date = getattr(article, "date", None)
    if date is None:
        normalized_date = datetime.max.replace(tzinfo=UTC)
    elif date.tzinfo is None:
        normalized_date = date.replace(tzinfo=UTC)
    else:
        normalized_date = date.astimezone(UTC)
    return (normalized_date, str(getattr(article, "source_path", "") or ""))


def deduplicate_article_slugs(generator):
    """Ensure every published article has a unique slug within its category."""
    seen_by_category = {}

    for article in sorted(generator.articles, key=_sort_key_for_slug_dedup):
        category_slug = article.category.slug if hasattr(article, "category") else ""
        seen = seen_by_category.setdefault(category_slug, set())

        base_slug = article.slug
        candidate = base_slug
        suffix = 1
        while candidate in seen:
            candidate = f"{base_slug}-{suffix}"
            suffix += 1

        article.slug = candidate
        seen.add(candidate)


def _normalize_content_relpath(path_value):
    """Normalize a repo-relative or content-relative path for matching."""
    normalized = str(path_value or "").strip().replace("\\", "/").lstrip("/")
    if normalized.startswith("content/"):
        normalized = normalized.removeprefix("content/")
    return normalized


def link_related_blogs(generator):
    """Attach matching published blog posts to each event's related_blogs list."""
    events_by_path = {}
    for article in generator.articles:
        if str(article.category).lower() == "events":
            article.related_blogs = []
            relpath = _normalize_content_relpath(article.get_relative_source_path())
            if relpath:
                events_by_path[relpath] = article

    for article in generator.articles:
        if str(article.category).lower() != "blog":
            continue
        raw_refs = getattr(article, "related_events", None)
        if not raw_refs:
            continue
        if isinstance(raw_refs, str):
            raw_refs = [raw_refs]

        for ref in raw_refs:
            event = events_by_path.get(_normalize_content_relpath(ref))
            if event is not None and article not in event.related_blogs:
                event.related_blogs.append(article)

    for event in events_by_path.values():
        event.related_blogs.sort(key=_sort_key_for_slug_dedup, reverse=True)


BLOG_INDEX_TITLE = "Blog"
BLOG_INDEX_SUMMARY = (
    "Event write-ups, student articles, and society announcements from the "
    "Trinity College Science Society (TCSS)."
)


def write_blog_index(generator, writer):
    """Render /blog/ with Pelican pagination (including when 0 posts exist)."""
    if getattr(generator, "_blog_index_written", False):
        return
    generator._blog_index_written = True

    blog_articles = [
        article
        for article in generator.articles
        if str(article.category).lower() == "blog"
    ]
    writer.write_file(
        "blog/index.html",
        generator.get_template("blog_index"),
        generator.context,
        relative_urls=generator.settings["RELATIVE_URLS"],
        paginated={"articles": blog_articles},
        template_name="blog_index",
        url="blog/",
        page_title=BLOG_INDEX_TITLE,
        page_summary=BLOG_INDEX_SUMMARY,
    )


FEEDS_INDEX_TITLE = "Web Feeds"
FEEDS_INDEX_SUMMARY = (
    "Subscribe to Trinity College Science Society (TCSS) talks, events, and "
    "blog posts via Atom / RSS web feeds."
)


def write_feeds_index(generator, writer):
    """Render /feeds/ directory page listing available Atom feeds."""
    if getattr(generator, "_feeds_index_written", False):
        return
    generator._feeds_index_written = True

    writer.write_file(
        "feeds/index.html",
        generator.get_template("feeds"),
        generator.context,
        relative_urls=generator.settings["RELATIVE_URLS"],
        template_name="feeds",
        url="feeds/",
        page_title=FEEDS_INDEX_TITLE,
        page_summary=FEEDS_INDEX_SUMMARY,
    )


def register():
    signals.article_generator_finalized.connect(add_event_status)
    signals.article_generator_finalized.connect(deduplicate_article_slugs)
    signals.article_generator_finalized.connect(link_related_blogs)
    signals.article_writer_finalized.connect(write_blog_index)
    signals.article_writer_finalized.connect(write_feeds_index)


register()

AUTHOR = None
SITENAME = "Trinity College Science Society"
SITEDESCRIPTION = (
    "Trinity College Science Society (TCSS), Cambridge's most active student "
    "science society, hosting weekly speaker talks, panels, quizzes, and socials."
)
SITEURL = ""
CURRENT_YEAR = datetime.now(UTC).year  # Build-time default; updated client-side by dynamic-dates.js
SPONSORS = load_sponsors()
SOCIAL_LINKS = load_social_links()
THEME_ASSET_HASHES = load_theme_asset_hashes()

PATH = "content"

TIMEZONE = "Europe/London"

DEFAULT_LANG = "en"

# Generate Atom feeds in both local preview and production builds
FEED_ALL_ATOM = "feeds/all.atom.xml"
CATEGORY_FEED_ATOM = "feeds/{slug}.atom.xml"
TRANSLATION_FEED_ATOM = None
AUTHOR_FEED_ATOM = None
AUTHOR_FEED_RSS = None

DEFAULT_PAGINATION = 10
# Only paginate the blog feed (prevents index.html from emitting index2.html once >10 articles exist)
PAGINATED_TEMPLATES = {"blog_index": None}
PAGINATION_PATTERNS = (
    (1, "{url}", "{save_as}"),
    (2, "{base_name}/page/{number}/", "{base_name}/page/{number}/index.html"),
)

# Uncomment following line if you want document-relative URLs when developing
RELATIVE_URLS = True

# Generate site map
PLUGINS = ["sitemap", "yaml_metadata"]

SITEMAP = {
    "format": "xml",
    "priorities": {"articles": 0.7, "indexes": 0.5, "pages": 0.9},
    "changefreqs": {"articles": "monthly", "indexes": "daily", "pages": "monthly"},
}

# ----------------------------------------------------------------------
# Additional settings by Max following Al Sweigart's blog
# https://inventwithpython.com/blog/pelican-tutorial.html#:~:text=(%20Y%2Fn)%20Y%20%3E%20Do%20you%20want,your%20website%20using%20Rackspace%20Cloud%20Files%3F%20(

LOAD_CONTENT_CACHE = False  # default was True
DELETE_OUTPUT_DIRECTORY = True  # default was False
INDEX_SAVE_AS = "index.html"  # default was 'index.html'
THEME = "theme"

# ----------------------------------------------------------------------
# URL & Directory Structure Rules
# ----------------------------------------------------------------------
# This determines folder structure (directory structure) in output

# Tells Pelican where to find content (and google verification HTML)
PAGE_PATHS = ["pages"]
ARTICLE_PATHS = ["events", "blog"]
# Assign category from folder explicitly, because Pelican skips USE_FOLDER_AS_CATEGORY when CATEGORY_SAVE_AS = ""
PATH_METADATA = r"(?P<category>events|blog)[/\\].*"
STATIC_PATHS = ["static", "extra", "cms"]
ARTICLE_EXCLUDES = ["cms"]
PAGE_EXCLUDES = ["cms"]
EXTRA_PATH_METADATA = {
    "extra/googlec08cdfc542823a7d.html": {"path": "googlec08cdfc542823a7d.html"},
    "extra/pages-index.html": {
        "path": "pages/index.html"
    },  # This is a rick roll for people who try to access the pages index page. It is not linked anywhere on the site, so it would take very deliberate effort to find it. It is a fun easter egg for those who do find it, and a deterrent for those who try to access the pages index page.
}

# Organize static pages into /pages/
PAGE_URL = "pages/{slug}.html"
PAGE_SAVE_AS = "pages/{slug}.html"

# Dynamically route articles by category (creates /events/ and /blog/ output folders)
ARTICLE_URL = "{category}/{slug}.html"
ARTICLE_SAVE_AS = "{category}/{slug}.html"

# Disable unused auto-generated pages to keep output clean
CATEGORY_URL = ""
CATEGORY_SAVE_AS = ""
AUTHOR_SAVE_AS = ""
AUTHORS_SAVE_AS = ""
ARCHIVES_SAVE_AS = ""
TAG_SAVE_AS = ""
TAGS_SAVE_AS = ""
CATEGORIES_SAVE_AS = ""  # Disables the generic multi-category overview page
