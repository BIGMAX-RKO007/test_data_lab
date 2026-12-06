"""文本解码。"""

from __future__ import annotations

from settings import ENCODING_CANDIDATES


def decode_text(
    data: bytes,
    candidates: tuple[str, ...] = ENCODING_CANDIDATES,
) -> tuple[str, str]:
    """按候选编码顺序解码；全部失败 utf-8(replace) 兜底。"""
    for encoding in candidates:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), "utf-8(replace)"
