"""Change detection. State lives in the vector store as file attributes, not on local disk."""
import hashlib


def content_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def classify(article_id, text_hash, store_files):
    """Compare one article with the files already in the store.

    Returns (status, obsolete file ids). A file only counts as current if its hash matches and
    it finished processing, so failed or interrupted uploads are retried and duplicates removed.
    """
    existing = [f for f in store_files if (f.attributes or {}).get("article_id") == str(article_id)]
    current = [f for f in existing if f.attributes.get("hash") == text_hash and f.status == "completed"]
    if current:
        return "skipped", [f.id for f in existing if f is not current[0]]
    return ("updated" if existing else "added"), [f.id for f in existing]
