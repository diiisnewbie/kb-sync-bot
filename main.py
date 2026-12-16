"""Daily job: scrape the help center and upload only new or changed articles."""
import logging
import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import openai
import requests
from dotenv import load_dotenv

from src import scraper, uploader
from src.state import classify, content_hash

log = logging.getLogger("main")
UPLOAD_WORKERS = 8  # each upload mostly waits for OpenAI to embed the file


def sync_article(client, store_id, store_files, article, filename, markdown):
    """Bring one article up to date. Returns (status, estimated chunks uploaded)."""
    try:
        text = uploader.with_citations(markdown)
        text_hash = content_hash(text)
        status, obsolete = classify(article["id"], text_hash, store_files)
        chunks = 0
        if status != "skipped":
            attributes = {
                "article_id": str(article["id"]),
                "hash": text_hash,
                "updated_at": article["updated_at"],
            }
            uploader.upload_file(client, store_id, filename, text, attributes)
            chunks = uploader.estimate_chunks(text)
            log.info("%s %s (~%d chunks)", status, filename, chunks)
        # Only after the new version is searchable, so the bot never loses the article.
        for file_id in obsolete:
            uploader.delete_file(client, store_id, file_id)
        return status, chunks
    except Exception as error:  # one bad article must not stop the others
        log.error("failed %s: %s", filename, error)
        return "failed", 0


def run():
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("API_KEY")
    if not api_key:
        log.error("OPENAI_API_KEY is not set")
        return 1
    client = openai.OpenAI(api_key=api_key, max_retries=5)
    store_id = uploader.get_vector_store(client, os.getenv("VECTOR_STORE_ID"))
    store_files = list(client.vector_stores.files.list(store_id, limit=100))

    articles = scraper.scrape(int(os.getenv("MAX_ARTICLES") or 0) or None)
    if not articles:
        log.error("No articles scraped")
        return 1

    with ThreadPoolExecutor(UPLOAD_WORKERS) as pool:
        results = list(pool.map(lambda a: sync_article(client, store_id, store_files, *a), articles))

    counts = Counter(status for status, _ in results)
    log.info(
        "Embedded %d files, ~%d chunks (estimated)",
        counts["added"] + counts["updated"],
        sum(chunks for _, chunks in results),
    )
    log.info(
        "SUMMARY added=%d updated=%d skipped=%d failed=%d",
        counts["added"], counts["updated"], counts["skipped"], counts["failed"],
    )
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    try:
        sys.exit(run())
    except (openai.OpenAIError, requests.RequestException) as error:
        log.error("Job failed: %s", error)
        sys.exit(1)
