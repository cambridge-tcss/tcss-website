# Trinity College Science Society (TCSS) Website

This repository hosts the source code and content for the Trinity College Science Society website (since 2026). The site is built with [Pelican](https://getpelican.com/) and automatically compiled and deployed via GitHub Actions twice daily and whenever changes are saved in the CMS or pushed to `main`.

---

## Editing Website Content (Pages CMS)

Committee members do not need to edit Markdown files on GitHub or install local development tools. All events, blog posts, pages, location guides, sponsors, and social links are managed through **Pages CMS**:

1. **Request Access:** Ask the current webmaster or committee to invite your email address via the CMS collaborator settings (no GitHub account is required to edit content).
2. **Open the Editor:** Go to `tcss.soc.srcf.net/cms` (which redirects to [`app.pagescms.org`](https://app.pagescms.org)). Log in with your GitHub account if you are an admin of the website, or your email if you are an invited collaborator.
3. **Publish Changes:** Clicking **Save** in the CMS commits your changes directly to this repository and triggers a GitHub Actions build. Updates typically go live within 1–2 minutes.

### Content Sections

* **Events (`content/events/`):** Manage talks, panels, socials, tours, and other society events.
  * **Status:** Set to `published` for the event to appear on the site, or `draft` to hide it.
  * **Event date & time:** **Event date** starts blank so you must pick the actual date (`YYYY-MM-DD`). Enter **Event time** in 24-hour format (e.g. `18:30-19:30`).
  * **Event type:** Choose from the dropdown, or select **Other** and fill in **Custom event type** below.
  * **Location:** This website hosts guides for some commonly used venues (such as Winstanley Lecture Theatre). Select a venue in **Location (with Guide)** to display it in the event metadata with an automatic link to its Location Guide (any newly added Location Guide appears here automatically). For venues without a guide, leave **Location (with Guide)** blank and fill in **Custom location** below. *(If both are filled in, the Location Guide selection takes precedence.)*
* **Blog Posts (`content/blog/`):** Publish write-ups, recaps, and announcements.
  * **Date:** **Date published** defaults to today's date.
  * **Related Events:** Optional. Select one or more existing events from the searchable dropdown—links to this blog post will automatically appear on each selected event's page once both are published.
* **About Us (`content/pages/about.md`):** Edit the society overview, committee list, contact details, and constitution link. Core index pages (`Events`, `Blog`) and internal routing/status fields are locked or hidden from the CMS to prevent accidental broken navigation links.
* **Location Guides (`content/pages/location_guides/`):** Create and update venue directions. Published guides appear automatically in the **Location (with Guide)** dropdown on events, and you can paste a Google Maps embed `src` URL into **Google Maps Embed URL** to display an interactive map at the bottom of the page.

### Uploading Images

* Pasting screenshots or images directly from the clipboard into the rich-text editor saves them with generic names (`image.png`, `image-1.png`, etc.) in an appropriate media folder. This should not cause problem for usage unless someone tries to upload a file with filenames that already exists in the folder. To keep descriptive filenames, save/rename the image on your computer first and insert it into body text by pressing `/` when editing and select 'Image'.

---

## Sponsors & Social Media

Both sections are managed directly in **Pages CMS**:

* **Sponsors (`Sponsors` in Pages CMS):** Add, reorder, or remove sponsors shown on the homepage. Each entry has a **Sponsor Name**, **Logo** (use a dark or coloured logo if the background is transparent, as the site background is white), and an optional **Website URL**. The sponsors section is hidden automatically when empty.
* **Social Links (`Social Links` in Pages CMS):** Add, reorder, or remove social icons shown in the site footer. Each entry has a **Platform Name**, **Icon** (use a light or white glyph if the background is transparent, as the footer is navy blue), and **Profile URL**. The social links section is hidden automatically when empty.

---

## Automated Maintenance

* **Copyright year:** The footer copyright year updates automatically during builds.
* **Constitution PDF:** Updating `content/documents/constitution.md` via `Constitution` in Pages CMS automatically recompiles and publishes `TCSS constitution.pdf` upon save.

---

## Annual Committee Handover

When handing over website administration to the incoming committee:

1. **Transfer GitHub Admin Access:** Add the incoming webmaster/president as an **Admin** (or Owner) of this GitHub repository under **Settings → Collaborators**.
2. **Update CMS Collaborators:** Have an admin sign into [`app.pagescms.org`](https://app.pagescms.org) with GitHub, open **Collaborators** for this repository, invite the incoming committee's email addresses, and remove outgoing editors.

---

## Local Development (For Webmasters)

Use these commands when editing templates, styles, `pelicanconf.py`, or build scripts locally before pushing to `main`:

1. **First-time environment setup:**
   ```bash
   python -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. **Rapid local development** (auto-reloads at `http://localhost:8000` when templates or content change; note that the Constitution PDF is not compiled and will not be accessible in this mode):
   ```bash
   .venv/bin/pelican -lr content
   ```
3. **Full local preview** (builds the Pelican site, compiles the Constitution PDF into `output/`, and serves the complete site at `http://127.0.0.1:8000`):
   ```bash
   .venv/bin/python scripts/serve_local.py
   ```
4. **Run the unit tests** (checks `pelicanconf.py` and the Constitution PDF builder):
   ```bash
   .venv/bin/python -m unittest discover -s tests -v
   ```
