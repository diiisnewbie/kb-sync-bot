"""Fetch help-center articles from Zendesk and convert them to clean Markdown."""
import logging
import re
import time
from pathlib import Path
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger(__name__)

API_URL = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json?per_page=100"
ARTICLES_DIR = Path("articles")


def fetch_articles(limit=None):
    """Return published articles, following next_page until it is null."""
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))

    articles = {}  # keyed by id: an article can shift between pages while we paginate
    url = API_URL
    while url and (limit is None or len(articles) < limit):
        response = session.get(url, timeout=30)
        response.raise_for_status()
        data = response.json()
        for article in data["articles"]:
            if not article["draft"] and article["body"]:
                articles[article["id"]] = article
        log.info("Fetched page %s/%s", data["page"], data["page_count"])
        url = data["next_page"]
        if url:
            time.sleep(0.5)
    return list(articles.values())[:limit]


def html_to_markdown(html):
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style"]):
        tag.decompose()

    # Markdown has no embeds, so keep the video or design as a plain link.
    for tag in soup(["iframe", "video"]):
        source = tag.find("source")
        src = tag.get("src") or (source.get("src") if source else None)
        if not src:
            tag.decompose()
            continue
        src = re.sub(r"^//", "https://", src)
        src = re.sub(
            r"^https://www\.youtube(?:-nocookie)?\.com/embed/([\w-]+).*",
            r"https://www.youtube.com/watch?v=\1",
            src,
        )
        link = soup.new_tag("a", href=src)
        link.string = tag.get("title") or "Embedded content"
        paragraph = soup.new_tag("p")
        paragraph.append(link)
        tag.replace_with(paragraph)

    # NOTE/TIP callouts are authored as one-column tables; a blockquote reads better.
    for table in soup("table"):
        rows = table("tr")
        if table.find("table") or any(len(row(["td", "th"])) != 1 for row in rows):
            continue
        for cell in table(["td", "th"]):
            cell.name = "div"
        for tag in table(["tbody", "thead", "tr", "colgroup"]):
            tag.unwrap()
        table.name = "blockquote"

    for heading in soup(["h1", "h2", "h3", "h4", "h5", "h6"]):
        for tag in heading(["strong", "b"]):
            tag.unwrap()
        if not heading.get_text(strip=True) and not heading.find("img"):
            heading.decompose()

    # The editor splits bold runs ("<b>P</b><b>review</b>"), which Markdown renders as "****".
    for tag in soup("strong"):
        while tag.next_sibling is not None and tag.next_sibling.name == "strong":
            following = tag.next_sibling.extract()
            tag.extend(list(following.contents))

    # A literal pipe would split a table cell in two.
    for cell in soup(["td", "th"]):
        for text in cell.find_all(string=re.compile(r"\|")):
            text.replace_with(text.replace("|", "\\|"))

    markdown = markdownify(
        str(soup),
        heading_style="ATX",
        bullets="-",
        escape_underscores=False,
        table_infer_header=True,
        # By default images in tables and headings are reduced to their alt text.
        keep_inline_images_in=sorted({img.parent.name for img in soup("img")}),
    )
    markdown = re.sub("[​﻿]", "", markdown.replace("\xa0", " "))
    # Promo line repeated at the end of many articles; the support contact after it stays.
    markdown = re.sub(r"OptiSigns is (?:the|a) leader in \[[^\]]*\]\([^)]*\)\.\s*", "", markdown)
    # Tidy whitespace everywhere except inside fenced code.
    parts = re.split(r"(```.*?```)", markdown, flags=re.S)
    parts[::2] = [re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", p)) for p in parts[::2]]
    return "".join(parts).strip()


def render_article(article):
    """Full file content. The URL comes first because the bot cites that line."""
    return (
        f"Article URL: {article['html_url']}\n\n"
        f"# {article['title'].strip()}\n\n"
        f"{html_to_markdown(article['body'])}\n"
    )


def article_filename(article):
    """`<id>-<slug>.md`, with the slug taken from the article URL."""
    tail = unquote(article["html_url"].rstrip("/").rsplit("/", 1)[-1])
    slug = re.sub(r"[\W_]+", "-", tail.removeprefix(str(article["id"]))).strip("-")[:80]
    return f"{article['id']}-{slug}.md" if slug else f"{article['id']}.md"


def scrape(limit=None):
    """Scrape everything into ARTICLES_DIR and return [(article, filename, markdown)]."""
    articles = fetch_articles(limit)
    ARTICLES_DIR.mkdir(exist_ok=True)
    for old in ARTICLES_DIR.glob("*.md"):  # generated output: renamed articles leave stale files
        old.unlink()
    results = []
    for article in articles:
        filename, markdown = article_filename(article), render_article(article)
        (ARTICLES_DIR / filename).write_text(markdown, encoding="utf-8", newline="\n")
        results.append((article, filename, markdown))
    log.info("Saved %d Markdown files to %s/", len(results), ARTICLES_DIR)
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    scrape()
