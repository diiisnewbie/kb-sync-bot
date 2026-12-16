from types import SimpleNamespace

from src.state import classify


def stored(file_id, text_hash, status="completed", article_id="1"):
    return SimpleNamespace(id=file_id, status=status, attributes={"article_id": article_id, "hash": text_hash})


def test_new_article_is_added():
    files = [stored("f1", "h", article_id="2"), SimpleNamespace(id="x", status="completed", attributes=None)]
    assert classify(1, "h", files) == ("added", [])


def test_same_hash_is_skipped():
    assert classify(1, "h", [stored("f1", "h")]) == ("skipped", [])


def test_changed_hash_is_updated_and_old_file_removed():
    assert classify(1, "new", [stored("f1", "old")]) == ("updated", ["f1"])


def test_unfinished_upload_is_retried():
    assert classify(1, "h", [stored("f1", "h", status="failed")]) == ("updated", ["f1"])


def test_leftover_duplicates_are_cleaned_up():
    files = [stored("f1", "old"), stored("f2", "h"), stored("f3", "h")]
    assert classify(1, "h", files) == ("skipped", ["f1", "f3"])
