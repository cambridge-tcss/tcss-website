# Contributor guidance

- The site builds with Pelican and `pelican-yaml-metadata`, deploys through GitHub Actions to GitHub Pages, and is fronted by an SRCF (Student-Run Computing Facility at the University of Cambridge) redirect. Pages CMS configuration lives in `.pages.yml`.
- Keep `.pages.yml` field definitions synchronized with metadata keys used by the theme templates.
- Keep `content/cms/index.html` excluded from Pelican content parsing so it is copied as a static file.
- Do not rely on GitHub Actions `schedule:` triggers for site updates (GitHub disables scheduled workflows after 60 days of repository inactivity, which is expected over summer vacation); keep date-dependent UI in `theme/static/js/dynamic-dates.js` with build-time defaults.
- Keep `README.md` up to date when changing how the website is operated or edited (especially workflows for human editors).
- Run `python -m unittest discover -s tests` before pushing changes to `pelicanconf.py` or `scripts/`.
- Write unit tests for behavioral invariants and silent-failure contracts (data parsing/sanitization, routing/pagination behavior, escaping/error resilience, cross-layer HTML↔JS `data-*`/class contracts, and generic build integrity such as every `sitemap.xml` `<loc>` resolving to a built file). Avoid pinning mutable CMS content filenames, specific HTML tags or non-contract CSS classes, UI copy, pure visual/Typst styling numbers, trivial type checks, or hardcoded copies of tunable constants (import or read `DEFAULT_PAGINATION`, `data-max-past`, `MAX_DIMENSION`, `MIN_BYTES`, etc. dynamically).
- Never commit secrets or SSH keys.
