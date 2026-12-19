"""Build tiny valid PDFs for tests, so we need no extra PDF-writing package."""


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_pdf(stream: str) -> bytes:
    """Wrap page content (an ASCII string) into a one-page PDF."""
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]

    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")

    xref_position = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_position}\n%%EOF\n"
    ).encode()
    return out


def make_pdf(lines: list[str]) -> bytes:
    """Return a one-page PDF containing the given lines of (ASCII) text."""
    content = ["BT", "/F1 12 Tf", "14 TL", "72 720 Td"]
    content += [f"({_escape(line)}) Tj T*" for line in lines]
    content.append("ET")
    return _build_pdf("\n".join(content))


def make_pdf_with_shift(parts: list[str], shift: int) -> bytes:
    """One line of text where `parts` are separated by a cursor jump, not a space.

    This is how LaTeX writes PDFs. `shift` is in thousandths of the font size
    (12 pt here): -160 moves the next part ~1.9 pt to the right (a word gap),
    +40 pulls it ~0.5 pt closer (tight kerning inside a word).
    """
    array = f" {shift} ".join(f"({_escape(part)})" for part in parts)
    content = ["BT", "/F1 12 Tf", "72 720 Td", f"[{array}] TJ", "ET"]
    return _build_pdf("\n".join(content))