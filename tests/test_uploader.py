from src.uploader import with_citations

URL = "Article URL: https://h.test/1"


def test_url_is_repeated_through_long_articles():
    paragraphs = [f"{i} " + "x" * 1000 for i in range(4)]
    text = with_citations("\n\n".join([URL, *paragraphs]))
    assert text.count(URL) == 4
    assert all(p in text for p in paragraphs)


def test_short_article_is_unchanged():
    assert with_citations(f"{URL}\n\n# Title\n\nBody\n") == f"{URL}\n\n# Title\n\nBody\n"


def test_url_is_never_inserted_inside_a_code_block():
    code = "```\n" + "a" * 1000 + "\n\n" + "b" * 1000 + "\n```"
    assert code in with_citations(f"{URL}\n\n{code}\n\nafter")
