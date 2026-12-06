"""Encoding detection."""

from __future__ import annotations

from settings import ENCODING_CANDIDATES


def decode_text(
    data: bytes,
    candidates: tuple[str, ...] = ENCODING_CANDIDATES,
) -> tuple[str, str]:
    for encoding in candidates:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), "utf-8(replace)"
