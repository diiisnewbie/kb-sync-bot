from types import SimpleNamespace

import main

ARTICLE = {"id": 1, "updated_at": "2026-01-01T00:00:00Z"}
OLD = [SimpleNamespace(id="old", status="completed", attributes={"article_id": "1", "hash": "x"})]


def sync(monkeypatch, upload):
    calls = []
    monkeypatch.setattr(main.uploader, "upload_file", lambda *a: calls.append("upload") or upload())
    monkeypatch.setattr(main.uploader, "delete_file", lambda c, s, file_id: calls.append(f"delete {file_id}"))
    monkeypatch.setattr(main.uploader, "estimate_chunks", lambda text: 1)
    return main.sync_article(None, "vs", OLD, ARTICLE, "1.md", "Article URL: u\n\nnew"), calls


def test_old_version_is_deleted_only_after_upload(monkeypatch):
    assert sync(monkeypatch, lambda: None) == (("updated", 1), ["upload", "delete old"])


def test_failed_upload_keeps_old_version(monkeypatch):
    def fail():
        raise RuntimeError("boom")

    assert sync(monkeypatch, fail) == (("failed", 0), ["upload"])
