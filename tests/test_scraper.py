from src.scraper import article_filename, html_to_markdown, render_article


def test_headings_links_and_lists_are_kept():
    md = html_to_markdown(
        '<h2><strong>Setup</strong></h2><ul><li><a href="#Step1">Step 1</a></li>'
        '<li><a href="/hc/en-us/articles/1">Guide</a></li></ul>'
    )
    assert "## Setup" in md
    assert "- [Step 1](#Step1)" in md
    assert "- [Guide](/hc/en-us/articles/1)" in md


def test_code_block_keeps_content_and_blank_lines():
    md = html_to_markdown("<pre><code>a_b = 1\n\n\n  c &lt; d | e\n</code></pre>")
    assert "```\na_b = 1\n\n\n  c < d | e\n" in md


def test_embeds_become_links():
    md = html_to_markdown(
        '<iframe src="//www.youtube-nocookie.com/embed/abc-1?rel=0"></iframe>'
        '<video title="Demo" src="https://x.test/v"></video>'
    )
    assert "(https://www.youtube.com/watch?v=abc-1)" in md
    assert "[Demo](https://x.test/v)" in md


def test_callout_table_becomes_blockquote():
    md = html_to_markdown(
        "<table><tbody><tr><td><p><strong>NOTE</strong></p></td></tr><tr><td>Careful.</td></tr></tbody></table>"
    )
    assert "> **NOTE**" in md
    assert "> Careful." in md
    assert "|" not in md


def test_data_table_uses_first_row_as_header_and_escapes_pipes():
    md = html_to_markdown("<table><tr><td>Key</td><td>Use</td></tr><tr><td>a|b</td><td>x</td></tr></table>")
    assert "| Key | Use |\n| --- | --- |\n| a\\|b | x |" in md


def test_editor_leftovers_are_cleaned():
    md = html_to_markdown("<h3><strong> </strong></h3><p><strong>P</strong><strong>review</strong> it</p>")
    assert md == "**Preview** it"


def test_image_nested_in_table_cell_is_kept():
    md = html_to_markdown(
        '<table><tr><td>A</td><td>B</td></tr><tr><td><figure><img alt="x" src="/i.png"></figure></td><td>b</td></tr></table>'
    )
    assert "![x](/i.png)" in md


def test_promo_line_is_removed_but_support_contact_stays():
    md = html_to_markdown(
        '<p>OptiSigns is the leader in <a href="https://x.test/">digital signage software</a>. Contact support.</p>'
    )
    assert md == "Contact support."


def test_scripts_styles_and_invisible_characters_are_removed():
    assert html_to_markdown("<style>p{}</style><script>x()</script><p>a\xa0b​</p>") == "a b"


def test_article_starts_with_url_and_filename_has_id_and_slug():
    article = {
        "id": 12,
        "title": "Hi there ",
        "body": "<p>Body</p>",
        "html_url": "https://h.test/hc/en-us/articles/12-What-s-%E2%80%93-New",
    }
    assert render_article(article) == f"Article URL: {article['html_url']}\n\n# Hi there\n\nBody\n"
    assert article_filename(article) == "12-What-s-New.md"
