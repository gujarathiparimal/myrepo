"""Text extraction from files (FR-02).

- Digital PDFs: read the text page by page (US-04).
- Images and scanned PDF pages are read with the vision model instead (see ocr.py, US-05).
- Word files: read paragraphs and tables, grouped into sections (US-20).
"""

import io
import logging

import pdfplumber
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.config import Settings
from app.core.errors import ExtractionError, InvalidInputError
from app.schemas.common import PageText

logger = logging.getLogger(__name__)


def extract_pdf_pages(content: bytes) -> list[PageText]:
    """Read the text of every page of a digital PDF.

    Page numbers start at 1 and are kept, so later we can say
    "this fact comes from page 3".
    """
    pages: list[PageText] = []
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page_number, page in enumerate(pdf.pages, start=1):
                text = (page.extract_text() or "").strip()
                pages.append(PageText(page_number=page_number, text=text, method="text"))
    except Exception as exc:  # noqa: BLE001 - pdfplumber/pdfminer raise many different error types
        logger.exception("PDF text extraction failed")
        raise ExtractionError(
            "We could not read the text from this PDF. Try another file."
        ) from exc

    logger.info("Extracted text from %d PDF page(s)", len(pages))
    return pages


def extract_docx_sections(content: bytes, settings: Settings) -> list[PageText]:
    """Read the text of a Word file and group it into numbered sections.

    A Word file has no fixed pages (they depend on the printer and fonts), so we cut the text
    into sections of about `docx_section_chars` characters. They play the role of pages when
    we say where a fact comes from ("Section 2").
    """
    try:
        blocks = read_docx_blocks(Document(io.BytesIO(content)))
    except Exception as exc:  # noqa: BLE001 - python-docx raises many different error types
        logger.exception("Word text extraction failed")
        raise ExtractionError("We could not read the text from this Word file. Try another file.") from exc

    total_chars = sum(len(block) for block in blocks)
    if total_chars == 0:
        raise ExtractionError(
            "This Word file has no readable text. If it only contains pictures, "
            "save the pictures as images and upload those instead.",
            code="no_text",
        )
    if total_chars > settings.max_docx_chars:
        raise InvalidInputError(
            f"This Word file is too long ({total_chars:,} characters). "
            f"The limit is {settings.max_docx_chars:,} characters. Please upload a shorter extract.",
            code="too_long",
        )

    sections = group_into_sections(blocks, settings.docx_section_chars)
    logger.info("Extracted %d characters from a Word file in %d section(s)", total_chars, len(sections))
    return [
        PageText(page_number=number, text=text, method="docx")
        for number, text in enumerate(sections, start=1)
    ]


def read_docx_blocks(document) -> list[str]:
    """Return the paragraphs and table rows of a Word document, in reading order.

    `iter_inner_content` gives paragraphs and tables in the order they appear, so a table
    stays between the paragraphs that surround it. Empty paragraphs are skipped.
    """
    blocks: list[str] = []
    for item in document.iter_inner_content():
        if isinstance(item, Paragraph):
            text = item.text.strip()
            if text:
                blocks.append(text)
        elif isinstance(item, Table):
            for row in item.rows:
                cells = []
                for cell in row.cells:
                    text = cell.text.strip()
                    # A merged cell is returned once per column it spans; keep it only once.
                    if text and (not cells or cells[-1] != text):
                        cells.append(text)
                if cells:
                    blocks.append(" | ".join(cells))
    return blocks


def group_into_sections(blocks: list[str], max_chars: int) -> list[str]:
    """Join blocks into sections of at most `max_chars`, never cutting a block in the middle.

    A single block longer than `max_chars` gets its own section; the chunker splits it later.
    """
    sections: list[str] = []
    current = ""
    for block in blocks:
        if current and len(current) + len(block) + 2 > max_chars:
            sections.append(current)
            current = ""
        current = f"{current}\n\n{block}" if current else block
    if current:
        sections.append(current)
    return sections


def find_pages_needing_ocr(pages: list[PageText], min_chars: int) -> list[int]:
    """Return the page numbers that have (almost) no text.

    A scanned PDF is just pictures of pages, so the text layer is empty.
    Those pages must be read with OCR instead (US-05).
    """
    return [page.page_number for page in pages if len(page.text) < min_chars]
