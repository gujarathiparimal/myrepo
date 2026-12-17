"""Input validation (FR-01): decide if an upload or topic is acceptable.

This runs BEFORE any parsing, OCR or embedding, so bad input is rejected early
and cheaply. Each check raises an error with a clear, learner-friendly message.
"""

import io
import logging
import re
import zipfile
from dataclasses import dataclass
from typing import Literal

from docx import Document
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.config import Settings
from app.core.errors import (
    FileTooLargeError,
    InvalidInputError,
    UnsupportedFileTypeError,
)
from app.utils.files import sanitize_filename

logger = logging.getLogger(__name__)

# The first bytes of a real file identify its type ("magic bytes"). A file named
# "notes.pdf" that does not start with "%PDF-" is not really a PDF.
MAGIC_BYTES = {
    "pdf": (b"%PDF-",),
    "docx": (b"PK\x03\x04",),  # a .docx is a zip file, and every zip file starts with "PK"
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
}

# Old Word files (.doc) and password-protected Word files both start with this header.
OLE_HEADER = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

# MIME types browsers send for our file types. "octet-stream" means "unknown"
# and is accepted because the magic-bytes check is the more reliable test.
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/png",
    "image/jpeg",
    "image/jpg",
    "application/octet-stream",
}


@dataclass
class ValidatedFile:
    """The result of a successful upload validation."""

    safe_filename: str
    extension: str
    kind: Literal["pdf", "docx", "image"]
    size_bytes: int
    page_count: int  # PDFs: number of pages; images and Word files: 1 (Word has no pages)


def validate_upload(
    filename: str | None,
    content: bytes,
    content_type: str | None,
    settings: Settings,
) -> ValidatedFile:
    """Run every file check in order. Raises an AppError on the first problem."""
    safe_name = sanitize_filename(filename)
    extension = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""

    # 1. Type: extension, MIME type, and the real file signature must all agree.
    if extension == "doc":
        raise UnsupportedFileTypeError(
            f"'{safe_name}' is an old Word format (.doc). Please open it in Word, "
            "choose Save As, and save it as .docx."
        )
    if extension not in settings.allowed_extension_list or extension not in MAGIC_BYTES:
        allowed = ", ".join(settings.allowed_extension_list).upper()
        raise UnsupportedFileTypeError(
            f"'{safe_name}' is not a supported file type. Please upload one of: {allowed}."
        )
    if content_type and content_type.lower() not in ALLOWED_CONTENT_TYPES:
        raise UnsupportedFileTypeError(
            f"The file type '{content_type}' is not supported. Please upload a PDF, Word (.docx), PNG or JPG file."
        )

    # 2. Size: not empty, not too big.
    size = len(content)
    if size == 0:
        raise InvalidInputError("The uploaded file is empty.", code="empty_file")
    if size > settings.max_upload_bytes:
        raise FileTooLargeError(
            f"The file is larger than the {settings.max_upload_mb} MB limit. "
            "Please upload a smaller file."
        )

    # 3. Signature: the content must really be what the extension claims.
    if extension == "docx" and content.startswith(OLE_HEADER):
        # Word wraps a password-protected file in this older container, so we can tell the learner why.
        raise InvalidInputError(
            "This Word file is password protected (or is an old .doc file). "
            "Please remove the password, save it as a normal .docx and upload it again.",
            code="password_protected",
        )
    if not content.startswith(MAGIC_BYTES[extension]):
        raise UnsupportedFileTypeError(
            f"'{safe_name}' does not look like a real .{extension} file "
            "(its content does not match its extension)."
        )

    # 4. Readability: the file must open without errors.
    if extension == "pdf":
        kind: Literal["pdf", "docx", "image"] = "pdf"
        page_count = check_pdf_readable(content, settings.max_pdf_pages)
    elif extension == "docx":
        kind = "docx"
        check_docx_readable(content, settings.max_docx_unpacked_mb)
        page_count = 1
    else:
        kind = "image"
        check_image_readable(content)
        page_count = 1

    logger.info("Upload validated: name=%s kind=%s size=%d pages=%d", safe_name, kind, size, page_count)
    return ValidatedFile(
        safe_filename=safe_name,
        extension=extension,
        kind=kind,
        size_bytes=size,
        page_count=page_count,
    )


def check_pdf_readable(content: bytes, max_pages: int) -> int:
    """Make sure the PDF opens, is not password protected, and has a sane page count.

    Returns the number of pages.
    """
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            # Some PDFs are "encrypted" with an empty password and open fine.
            # decrypt("") returns 0 when a real password is needed.
            if reader.decrypt("") == 0:
                raise InvalidInputError(
                    "This PDF is password protected. Please remove the password and upload it again.",
                    code="password_protected",
                )
        page_count = len(reader.pages)
    except InvalidInputError:
        raise  # our own message from above - pass it through unchanged
    except (PyPdfError, ValueError, KeyError, OSError, NotImplementedError) as exc:
        logger.warning("PDF could not be opened: %s", exc)
        raise InvalidInputError(
            "This PDF appears to be corrupted and could not be opened.", code="corrupted_file"
        ) from exc

    if page_count == 0:
        raise InvalidInputError("This PDF has no pages.", code="empty_file")
    if page_count > max_pages:
        raise InvalidInputError(
            f"This PDF has {page_count} pages. The limit is {max_pages} pages. "
            "Please upload a shorter extract.",
            code="too_many_pages",
        )
    return page_count


def check_docx_readable(content: bytes, max_unpacked_mb: int) -> None:
    """Make sure this is a real Word document that opens, and is not a "zip bomb".

    A .docx is a zip file containing XML. Many other files are zips too (Excel, PowerPoint...),
    so we check that the Word part, "word/document.xml", is inside.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()
            unpacked_bytes = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile as exc:
        logger.warning("Word file is not a valid zip: %s", exc)
        raise InvalidInputError(
            "This Word file appears to be corrupted and could not be opened.", code="corrupted_file"
        ) from exc

    if "word/document.xml" not in names:
        raise UnsupportedFileTypeError("This file is not a Word document (.docx).")

    # A small zip can unpack to gigabytes. The sizes are stored in the zip index,
    # so we can refuse it BEFORE unpacking anything.
    if unpacked_bytes > max_unpacked_mb * 1024 * 1024:
        raise InvalidInputError(
            "This Word file is too large once unpacked. Please upload a shorter document.",
            code="file_too_large_unpacked",
        )

    try:
        Document(io.BytesIO(content))
    except Exception as exc:  # noqa: BLE001 - python-docx raises many different error types
        logger.warning("Word file could not be opened: %s", exc)
        raise InvalidInputError(
            "This Word file appears to be corrupted and could not be opened.", code="corrupted_file"
        ) from exc


def check_image_readable(content: bytes) -> None:
    """Make sure the image opens and is not corrupted."""
    try:
        with Image.open(io.BytesIO(content)) as image:
            image.verify()  # checks file integrity without decoding every pixel
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        logger.warning("Image could not be opened: %s", exc)
        raise InvalidInputError(
            "This image appears to be corrupted and could not be opened.", code="corrupted_file"
        ) from exc


def validate_topic(topic: str, settings: Settings) -> str:
    """Clean and check a topic / chapter name. Returns the cleaned topic."""
    cleaned = re.sub(r"\s+", " ", topic).strip()  # collapse repeated spaces/newlines

    if len(cleaned) < settings.min_topic_chars:
        raise InvalidInputError(
            f"Please enter a topic with at least {settings.min_topic_chars} characters.",
            code="topic_too_short",
        )
    if len(cleaned) > settings.max_topic_chars:
        raise InvalidInputError(
            f"The topic is too long. Please keep it under {settings.max_topic_chars} characters.",
            code="topic_too_long",
        )
    if not re.search(r"[A-Za-z]", cleaned):
        raise InvalidInputError(
            "The topic must contain some letters, for example 'Photosynthesis'.",
            code="invalid_topic",
        )
    return cleaned
