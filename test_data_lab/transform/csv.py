"""CSV 解析。"""

from __future__ import annotations

import csv
import io

from settings import CSV_NAME, ENCODING_CANDIDATES
from ..model import CsvDoc
from .decode import decode_text
from .tables import parse_sectioned_rows


def parse_csv(
    raw: bytes,
    name: str = CSV_NAME,
    encoding_candidates: tuple[str, ...] = ENCODING_CANDIDATES,
) -> CsvDoc:
    """bytes → CsvDoc；纯函数；UTF-8 BOM；用 csv.reader 不拆字段内逗号。"""
    del name  # 保留参数用于 API 对称/缓存 key；不影响解析
    text, encoding = decode_text(raw, encoding_candidates)
    rows = list(csv.reader(io.StringIO(text)))
    table = parse_sectioned_rows(rows)
    return CsvDoc(
        raw=raw,
        text=text,
        encoding=encoding,
        headers=table.headers,
        rows=table.rows,
        sections=table.sections,
        error=table.error,
    )
