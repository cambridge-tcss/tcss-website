# Trinity College Science Society (TCSS) Website

This repository hosts the source code and content for the Trinity College Science Society website (since 2026). The site is built with [Pelican](https://getpelican.com/) and automatically compiled and deployed via GitHub Actions whenever changes are saved in the CMS or pushed to `main`.

---

## Editing Website Content (Pages CMS)

Committee members do not need to edit Markdown files on GitHub or install local development tools. Events, blog posts, location guides, the About Us page, the constitution, sponsors, and social links are all managed through **Pages CMS**:

1. **Request Access:** Ask the current webmaster or committee to invite your email address via the CMS collaborator settings (no GitHub account is required to edit content).
2. **Open the Editor:** Go to `tcss.soc.srcf.net/cms` (which redirects to [`app.pagescms.org`](https://app.pagescms.org)). Log in with your GitHub account if you are an admin of the website, or your email if you are an invited collaborator.
3. **Publish or Discard Changes:** While editing, unsaved changes are automatically kept in your local browser and a grey **Draft** button appears next to **Save** in the top right. Click **Save** to commit your changes directly to this repository and trigger a GitHub Actions build (updates typically go live within 1–2 minutes), or click **Draft → Discard** to discard your unsaved changes.

### Content Sections

* **Events (`content/events/`):** Manage talks, panels, socials, tours, and other society events.
  * **Status:** Set to `published` for the event to appear on the site, or `draft` to hide it.
  * **Event date & time:** **Event date** starts blank so you must pick the actual date (`YYYY-MM-DD`). Enter **Event time** in 24-hour format (e.g. `18:30-19:30`, or `19:00 onwards` if the end time is open-ended).
  * **Event type:** Choose from the dropdown, or select **Other** and fill in **Custom event type** below.
  * **Location:** This website hosts guides for commonly used venues (such as Winstanley Lecture Theatre). Select a venue in **Location (with Guide)** to link it automatically to its Location Guide (guides still set to `draft` appear as `(draft)` and display as plain text without a link until published). For venues without a guide, leave **Location (with Guide)** blank and fill in **Custom location** below. *(If both are filled in, the Location Guide selection takes precedence.)*
* **Blog Posts (`content/blog/`):** Publish write-ups, recaps, and announcements.
  * **Date:** **Date published** defaults to today's date.
  * **Author:** Optional—leave blank if no individual byline should be shown.
  * **Related Events:** Optional. Select one or more existing events from the searchable dropdown (events still in `draft` are marked `(draft)`)—links to this blog post will automatically appear on each selected event's page once both are published.
* **Location Guides (`content/pages/location_guides/`):** Create and update venue directions. Published guides link automatically when chosen in **Location (with Guide)** on events. To show an interactive map at the bottom, click **Share → Embed a map → Copy HTML** in Google Maps and paste the copied HTML into **Google Maps Embed HTML** (pasting just the embed `src` URL also works)—an **Interactive Map** heading and embedded map will appear automatically when a valid Google Maps embed is provided (no need to add a heading in the body).
* **About Us (`content/pages/about.md`):** Edit the society overview, committee list, contact details, and search/preview summary (leave the Constitution download link at the bottom intact).
* **Constitution (`content/documents/constitution.md`):** Edit the Society Constitution in the rich-text editor (keep section headings formatted as headings, main clauses as numbered lists, and sub-clauses like `(a)` or `(i)` as nested bullet items). Saving triggers an automatic rebuild of `constitution.pdf` (see **Automated Maintenance** below).

### Adding & Uploading Images

* **Inserting images into body text** (*Events*, *Blog Posts*, *About Us*, *Location Guides*): Pasting screenshots or images directly from the clipboard uploads them into the section's media folder with generic names (`image.png`, `image-1.png`, etc.). To keep descriptive filenames—or avoid colliding with an existing filename—save/rename the image on your computer first and insert it by pressing `/` in the editor and choosing **Image**.
* **Uploading media directly:** You can also upload images via the **Media** folders in the sidebar, or directly when picking a logo or icon in **Sponsors** and **Social Links**.
* **Keep image sizes small:** Large PNG and JPEG uploads are automatically resized and converted to WebP at deploy time, though uploading reasonably sized images still helps keep the git repository tidy.

---

## Sponsors & Social Media

Both sections are managed directly in **Pages CMS**:

* **Sponsors (`Sponsors` in Pages CMS):** Add, reorder, or remove sponsors shown on the homepage. Each entry has a **Sponsor Name**, **Logo** (use a dark or coloured logo if the background is transparent, as the site background is white), and an optional **Website URL**. The sponsors section is hidden automatically when empty.
* **Social Links (`Social Links` in Pages CMS):** Add, reorder, or remove social icons shown in the site footer. Each entry has a **Platform Name**, **Icon** (use a light or white glyph if the background is transparent, as the footer is navy blue), and **Profile URL**. The social links section is hidden automatically when empty.

---

## Automated Maintenance

* **Dynamic dates & copyright year:** Upcoming/past event listings, the today highlight, and the footer copyright year update automatically in the browser (with build-time defaults for crawlers and non-JS visitors).
* **Constitution PDF:** Updating the Constitution via **Constitution** in Pages CMS automatically recompiles `constitution.pdf`; the latest PDF will be available to download from the **About Us** page 1–2 minutes after saving.
* **Image optimization:** During deployment, large PNG and JPEG uploads in the Events, Blog, Location Guides, and About Us media folders are automatically resized (up to 1600 px) and converted to WebP in the published site—leaving sponsor logos, social icons, and source files in Pages CMS untouched.

---

## Annual Committee Handover

When handing over website administration to the incoming committee:

1. **Transfer GitHub Admin Access:** Add the incoming webmaster/president as an **Admin** (or Owner) of this GitHub repository under **Settings → Collaborators**.
2. **Update CMS Collaborators:** Have an admin sign into [`app.pagescms.org`](https://app.pagescms.org) with GitHub, open **Collaborators** for this repository, invite the incoming committee's email addresses, and remove outgoing editors.

---

## Local Development (For Webmasters)

Useful commands when working locally on templates, styles, `pelicanconf.py`, or build scripts (use the local preview servers freely while experimenting, and run the unit tests before pushing changes to `main`):

1. **First-time environment setup:**
   ```bash
   python -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. **Rapid local development** (auto-reloads at `http://127.0.0.1:8000` when templates or content change; note that the Constitution PDF is not compiled and will not be accessible in this mode):
   ```bash
   .venv/bin/pelican -lr content
   ```
   > **Note:** Local builds and tests use `pelicanconf.py` (`SITEURL = ""`), so Pelican prints `Feeds generated without SITEURL or FEED_DOMAIN set properly may not be valid`. This is expected and harmless—Atom feeds stay enabled locally so `/feeds/` can be previewed, while production deployments use `publishconf.py` with the live `SITEURL`.
  
3. **Full local preview** (builds the Pelican site, optimizes content images, compiles the Constitution PDF into `output/`, and serves the complete site at `http://127.0.0.1:8000`):
   ```bash
   .venv/bin/python scripts/serve_local.py
   ```
4. **Run the unit tests** (checks `pelicanconf.py`, image optimization, and the Constitution PDF builder):
   ```bash
   .venv/bin/python -m unittest discover -s tests -v
   ```

### Miscellaneous

* **Intentional `/pages/` Easter Egg:** `content/extra/pages-index.html` (mapped to `pages/index.html` via `EXTRA_PATH_METADATA` in `pelicanconf.py`) acts as an index placeholder for `/pages/`—preventing visitors from hitting an unstyled directory listing (on local/indexed servers) or an unstyled 404 page (on GitHub Pages)—and serves as a light-hearted rickroll deterrent for curious visitors poking around for "broken" bare directory links. It is unlinked anywhere on the site and harmless; you can replace it (e.g. with a redirect to `/`) or remove it by deleting `content/extra/pages-index.html` and its `EXTRA_PATH_METADATA` entry in `pelicanconf.py`.
* **Constitution PDF Typography:** The Constitution PDF layout in `scripts/build_constitution_pdf.py` is intended to follow the legal typography guidelines in [Typography for Lawyers](https://typographyforlawyers.com/) (e.g. legible serif body text, proportional line and paragraph spacing, headings kept with following text with more space above than below, and structured hanging-indent lists).
