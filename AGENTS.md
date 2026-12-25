# Contributor guidance

- The site builds with Pelican and `pelican-yaml-metadata`, deploys through GitHub Actions to GitHub Pages, and is fronted by an SRCF (Student-Run Computing Facility at the University of Cambridge) redirect. Pages CMS configuration lives in `.pages.yml`.
- Keep `.pages.yml` field definitions synchronized with metadata keys used by the theme templates.
- Keep `content/cms/index.html` excluded from Pelican content parsing so it is copied as a static file.
- Do not rely on GitHub Actions `schedule:` triggers for site updates (GitHub disables scheduled workflows after 60 days of repository inactivity, which is expected over summer vacation); keep date-dependent UI in `theme/static/js/dynamic-dates.js` with build-time defaults.
- Keep `README.md` up to date when changing how the website is operated or edited (especially workflows for human editors).
- Run `python -m unittest discover -s tests` before pushing changes to `pelicanconf.py` or `scripts/`.
- Never commit secrets or SSH keys.
