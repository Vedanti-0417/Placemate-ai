"""Extract text from an uploaded PDF."""
import io
import logging

from pypdf import PdfReader

log = logging.getLogger("placemate.pdf")

MIN_TEXT_CHARS = 100  # below this the PDF is probably a scanned image


class PdfError(Exception):
    """Raised with a user-friendly message."""


def extract_text(data: bytes, min_chars: int = MIN_TEXT_CHARS, max_pages: int = 5) -> str:
    if not data.startswith(b"%PDF"):
        raise PdfError("File is not a valid PDF")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise PdfError("Password-protected PDFs are not supported")
        pages = [(page.extract_text() or "") for page in reader.pages[:max_pages]]
    except PdfError:
        raise
    except Exception as exc:  # pypdf can raise many kinds of errors on odd real-world PDFs
        log.warning("PDF could not be parsed: %s: %s", type(exc).__name__, exc)
        raise PdfError("Could not read this PDF. Try exporting it again as a standard PDF.")

    text = "\n".join(pages).strip()
    if len(text) < min_chars:
        raise PdfError("Could not extract text. Scanned/image PDFs are not supported; export a text PDF.")
    return text
