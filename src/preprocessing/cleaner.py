"""Conservative text cleaning that preserves scientific meaning."""

from __future__ import annotations

import re


_HORIZONTAL_SPACE_RE = re.compile(r"[\t\v\f ]+")
_LIST_PREFIX_RE = re.compile(r"^\s*(?:[-*+•]|\d+[.)]|[A-Za-z][.)])\s+")


def _looks_like_safe_pdf_wrap(previous: str, current: str) -> bool:
    """Return whether two adjacent non-blank lines are safe to join."""

    if not previous or not current:
        return False
    if _LIST_PREFIX_RE.match(previous) or _LIST_PREFIX_RE.match(current):
        return False
    if previous.endswith((".", "!", "?", ":", ";", "|")):
        return False
    if previous.isupper() or (len(previous) < 80 and previous.istitle()):
        return False
    first = current.lstrip()[:1]
    return bool(first and (first.islower() or first in "(<≤≥µμ"))


def _repair_line_wraps(text: str) -> str:
    lines = text.split("\n")
    repaired: list[str] = []
    for line in lines:
        if repaired and repaired[-1] and line and _looks_like_safe_pdf_wrap(repaired[-1], line):
            if repaired[-1].endswith("-") and line[:1].islower():
                repaired[-1] = repaired[-1][:-1] + line.lstrip()
            else:
                repaired[-1] = repaired[-1].rstrip() + " " + line.lstrip()
        else:
            repaired.append(line)
    return "\n".join(repaired)


def clean_text(text: str, *, repair_line_wraps: bool = False) -> str:
    """Normalize layout noise without altering punctuation or scientific symbols."""

    normalized = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    normalized = "\n".join(_HORIZONTAL_SPACE_RE.sub(" ", line).rstrip() for line in normalized.split("\n"))
    if repair_line_wraps:
        normalized = _repair_line_wraps(normalized)
    normalized = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", normalized)
    return normalized.strip()
