"""Upload Markdown articles to an OpenAI vector store."""
import logging
import math

import openai
import tiktoken

log = logging.getLogger(__name__)

STORE_NAME = "kb-sync-bot"
CHUNK_TOKENS = 800
OVERLAP_TOKENS = 400
CHUNKING = {
    "type": "static",
    "static": {"max_chunk_size_tokens": CHUNK_TOKENS, "chunk_overlap_tokens": OVERLAP_TOKENS},
}


CITATION_EVERY_CHARS = 1500  # about half a chunk, so nearly every chunk contains the line


def with_citations(markdown):
    """Repeat the "Article URL:" line through the text, between blocks and outside code.

    The bot only sees the retrieved chunks. With the URL on the first line alone, 73% of
    chunks had no URL and the bot could not cite its source.
    """
    url_line = markdown.split("\n", 1)[0]
    blocks, since, in_code = [], 0, False
    for block in markdown.split("\n\n"):
        if blocks and not in_code and since + len(block) > CITATION_EVERY_CHARS:
            blocks.append(url_line)
            since = 0
        blocks.append(block)
        since += len(block)
        if block.count("```") % 2:
            in_code = not in_code
    return "\n\n".join(blocks)


def estimate_chunks(text):
    """Estimate, because the API does not report how many chunks a file produced."""
    tokens = len(tiktoken.get_encoding("cl100k_base").encode(text, disallowed_special=()))
    return 1 + max(0, math.ceil((tokens - CHUNK_TOKENS) / (CHUNK_TOKENS - OVERLAP_TOKENS)))


def get_vector_store(client, store_id=None):
    """Use the given id, else reuse the store with our name, else create it.

    Finding it by name is what makes a second run without VECTOR_STORE_ID skip everything.
    """
    if store_id:
        store = client.vector_stores.retrieve(store_id)
    else:
        store = next((s for s in client.vector_stores.list() if s.name == STORE_NAME), None)
        if store is None:
            store = client.vector_stores.create(name=STORE_NAME)
            log.info("Created vector store %s", store.id)
    log.info("Using vector store %s (%s)", store.id, store.name)
    return store.id


def upload_file(client, store_id, filename, text, attributes):
    """Upload one file and wait until it is embedded."""
    file = client.files.create(file=(filename, text.encode("utf-8")), purpose="assistants")
    try:
        result = client.vector_stores.files.create_and_poll(
            file.id,
            vector_store_id=store_id,
            attributes=attributes,
            chunking_strategy=CHUNKING,
            max_wait_seconds=300,
        )
        if result.status != "completed":
            raise RuntimeError(f"{filename}: {result.status} {result.last_error}")
    except Exception:
        delete_file(client, store_id, file.id)  # do not leave a half-processed file behind
        raise


def delete_file(client, store_id, file_id):
    """Remove a file from the store and from the account (the first does not imply the second)."""
    for delete in (
        lambda: client.vector_stores.files.delete(file_id, vector_store_id=store_id),
        lambda: client.files.delete(file_id),
    ):
        try:
            delete()
        except openai.NotFoundError:
            pass  # already gone: listings lag a few seconds behind deletes
