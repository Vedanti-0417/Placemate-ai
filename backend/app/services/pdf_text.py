"""Extract text from an uploaded PDF."""
import io

from pypdf import PdfReader
from pypdf.errors import PyPdfError

MIN_TEXT_CHARS = 100  # below this the PDF is probably a scanned image


class PdfError(Exception):
    """Raised with a user-friendly message."""


def extract_text(data: bytes) -> str:
    if not data.startswith(b"%PDF"):
        raise PdfError("File is not a valid PDF")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise PdfError("Password-protected PDFs are not supported")
        pages = [(page.extract_text() or "") for page in reader.pages[:5]]  # resumes are short
    except PdfError:
        raise
    except (PyPdfError, ValueError, OSError, KeyError):
        raise PdfError("Could not read this PDF; it may be corrupted")

    text = "\n".join(pages).strip()
    if len(text) < MIN_TEXT_CHARS:
        raise PdfError("Could not extract text. Scanned/image PDFs are not supported; export a text PDF.")
    return text
