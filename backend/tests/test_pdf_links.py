from pdf_helpers import make_pdf, make_pdf_with_link

from app.services.pdf_extract import extract_text


def test_hidden_link_url_is_recovered():
    pdf = make_pdf_with_link("Demo App |", "GitHub", "https://github.com/jane/demo")
    result = extract_text(pdf)

    # The URL is not part of the page text...
    assert "github.com" not in result.text
    # ...but it is recovered, with the clickable word and the line it sits on.
    assert len(result.links) == 1
    link = result.links[0]
    assert link.url == "https://github.com/jane/demo"
    assert link.text == "GitHub"
    assert "Demo App" in link.line


def test_pdf_without_links_has_empty_link_list():
    assert extract_text(make_pdf(["Just plain text on this page, no links."])).links == []


def test_non_web_links_are_ignored():
    pdf = make_pdf_with_link("Demo App |", "Open", "file:///etc/passwd")
    assert extract_text(pdf).links == []