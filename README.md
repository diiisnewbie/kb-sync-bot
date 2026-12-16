# kb-sync-bot

Scrapes a Zendesk help center (399 articles), converts it to clean Markdown and keeps an OpenAI vector store in sync. A support bot answers from that store and cites its sources. A daily job uploads only what changed.

**Daily job logs:** [GitHub Actions runs](https://github.com/diiisnewbie/kb-sync-bot/actions/workflows/daily.yml) (sign in to GitHub; open a run → *sync* → *Scrape and upload the delta*) · **First full upload:** [394 files, ~1,561 chunks](docs/first-run.txt) · **Sample output:** [`samples/`](samples)

## Setup

Copy `.env.sample` to `.env` and set `OPENAI_API_KEY`. The other variables are optional.

## Run

With Docker (runs once, exits 0 on success and 1 on failure):

```bash
docker build -t kb-sync-bot .
docker run --rm -e OPENAI_API_KEY=sk-... kb-sync-bot
```

Or with Python 3.12:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
python -m pytest                 # tests, no network or key needed
```

The first run on an empty account uploads everything (about 17 minutes). Set `MAX_ARTICLES=5` in `.env` for a quick try.

## How it works

1. **Scrape** (`src/scraper.py`): reads the Zendesk API. Keeps headings, links, tables, images and code; turns embedded videos into links; removes promo text.
2. **Diff** (`src/state.py`): compares a SHA-256 of each article with the hash stored on its vector store file. State lives in the store, so the container needs no disk.
3. **Upload** (`src/uploader.py`): uploads new and changed articles, and deletes an old version only after the new one is ready. Logs `added / updated / skipped / failed`.

**Chunking:** 800 tokens with 400 overlap. Most articles fit in a few chunks, and the overlap keeps step-by-step instructions from being cut between chunks. With the URL only on line 1, 73% of chunks had no source to cite, so the uploaded text repeats the `Article URL:` line about every 1,500 characters (now 0.2%). The API does not report chunk counts, so the logged number is an estimate.

## Assistant

Set up in the OpenAI Playground with `gpt-5.4-mini`, the system prompt from the brief and File search on the `kb-sync-bot` store. The Assistants API was shut down in August 2026, so this uses the Responses API.

<img src="docs/playground.png" alt="The bot answers 'How do I add a YouTube video?' in five bullets with an Article URL" width="560">

## Trade-offs

- GitHub Actions hosts the job: it runs the same Docker image and gives every run a linkable log.
- Articles removed from the help center stay in the store. Deleting them automatically risks data loss if a scrape comes back incomplete.
- Text inside screenshots is not indexed.
