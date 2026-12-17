"""Helpers for working with file names."""

import re
from pathlib import PurePath

MAX_FILENAME_LENGTH = 100


def sanitize_filename(raw_name: str | None) -> str:
    """Turn an untrusted upload name into a safe one.

    A user could upload a file called "../../secret.pdf" or "a<script>.pdf".
    We keep only the final part of the name and replace anything that is not a
    letter, digit, dot, dash or underscore, so it is safe to store and log.
    """
    # Windows and Linux use different separators; handle both.
    name = PurePath((raw_name or "").replace("\\", "/")).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    name = name.lstrip(".")  # no hidden files like ".env"
    name = name[:MAX_FILENAME_LENGTH]
    return name or "upload"
