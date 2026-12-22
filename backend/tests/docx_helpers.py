"""Build tiny Word (.docx) files for tests, so we need no extra package."""

import io
import zipfile
from xml.sax.saxutils import escape

NAMESPACES = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
)


def paragraph(text: str, *, bullet: bool = False, style: str = "") -> str:
    """One paragraph. A tab in the text becomes a Word tab and a newline a line break."""
    runs = ""
    for index, line in enumerate(text.split("\n")):
        if index:
            runs += "<w:r><w:br/></w:r>"
        for piece_index, piece in enumerate(line.split("\t")):
            if piece_index:
                runs += "<w:r><w:tab/></w:r>"
            runs += f'<w:r><w:t xml:space="preserve">{escape(piece)}</w:t></w:r>'
    numbering = ""
    if bullet:
        numbering = '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>'
    elif style:
        numbering = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>'
    return f"<w:p>{numbering}{runs}</w:p>"


def make_docx(body_xml: str) -> bytes:
    """A .docx whose document is `body_xml` (a string of <w:p> and <w:tbl> elements)."""
    document = f'<?xml version="1.0" encoding="UTF-8"?><w:document {NAMESPACES}><w:body>{body_xml}</w:body></w:document>'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", document)
    return out.getvalue()


def make_docx_from_paragraphs(*texts: str) -> bytes:
    return make_docx("".join(paragraph(text) for text in texts))