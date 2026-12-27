"""Render templates/ into static HTML for GitHub Pages, plus sitemap.xml and robots.txt."""

from datetime import date
from pathlib import Path

from app.site import BASE, NOT_FOUND, content, pages, render

API_BASE = ""


def destination(path):
    if path.endswith(".html"):
        return BASE / path.lstrip("/")
    return BASE / path.strip("/") / "index.html"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path.relative_to(BASE)}")


def sitemap(listing, site_url):
    today = date.today().isoformat()
    entries = "\n".join(
        f"  <url><loc>{site_url}{page['path']}</loc><lastmod>{today}</lastmod>"
        f"<priority>{page['priority']}</priority></url>"
        for page in listing
        if not page.get("noindex")
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n</urlset>\n"
    )


def build():
    listing = pages()
    site_url = content()["site"]["url"]
    for page in [*listing, NOT_FOUND]:
        write(destination(page["path"]), render(page, API_BASE))
    write(BASE / "sitemap.xml", sitemap(listing, site_url))
    write(BASE / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {site_url}/sitemap.xml\n")


if __name__ == "__main__":
    build()
