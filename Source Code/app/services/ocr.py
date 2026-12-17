"""OCR with the vision model (US-05).

Used for two cases:
- the learner uploads an image (PNG/JPG/JPEG);
- a PDF page has no text layer (a scanned page): we turn the page into a
  picture with pypdfium2 and read the picture.
"""

import io
import logging

import pypdfium2 as pdfium

from app.config import Settings
from app.core.errors import ExtractionError
from app.llm.base import LLMClient
from app.prompts.ocr import NO_TEXT_MARKER, OCR_INSTRUCTION
from app.schemas.common import PageText

logger = logging.getLogger(__name__)

MIME_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}


def read_text_from_image(image_bytes: bytes, mime_type: str, llm: LLMClient) -> str:
    """Send one image to the vision model. Returns the text ("" if there is none)."""
    answer = llm.read_image_text(image_bytes, mime_type, OCR_INSTRUCTION).strip()
    if NO_TEXT_MARKER in answer:
        return ""
    return answer


def render_pdf_page_to_png(pdf_bytes: bytes, page_number: int, scale: float) -> bytes:
    """Turn one PDF page (1-based) into PNG bytes. A higher scale gives a sharper picture."""
    pdf = pdfium.PdfDocument(pdf_bytes)
    try:
        page = pdf[page_number - 1]
        picture = page.render(scale=scale).to_pil()
        buffer = io.BytesIO()
        picture.save(buffer, format="PNG")
        return buffer.getvalue()
    finally:
        pdf.close()


def ocr_image_upload(image_bytes: bytes, extension: str, llm: LLMClient) -> list[PageText]:
    """OCR for an uploaded image: one image = one "page"."""
    text = read_text_from_image(image_bytes, MIME_TYPES[extension], llm)
    _require_some_text(text)
    return [PageText(page_number=1, text=text, method="ocr")]


def ocr_scanned_pdf_pages(
    pdf_bytes: bytes,
    pages: list[PageText],
    pages_needing_ocr: list[int],
    llm: LLMClient,
    settings: Settings,
) -> list[PageText]:
    """Fill in the text of scanned pages. Pages that already have text are kept as they are."""
    result = list(pages)
    for page_number in pages_needing_ocr:
        picture = render_pdf_page_to_png(pdf_bytes, page_number, settings.ocr_render_scale)
        text = read_text_from_image(picture, "image/png", llm)
        logger.info("OCR page %d: %d characters read", page_number, len(text))
        # Replace the empty page with the OCR result (pages are numbered from 1).
        result[page_number - 1] = PageText(page_number=page_number, text=text, method="ocr")

    # If the whole document is still (almost) empty, there is nothing to study.
    _require_some_text("".join(page.text for page in result))
    return result


def _require_some_text(text: str) -> None:
    """Raise a clear error when OCR found nothing, so we never index empty content."""
    if len(text.strip()) < 20:
        raise ExtractionError(
            "We could not read any text from this file. Please upload a clearer image or PDF."
        )
