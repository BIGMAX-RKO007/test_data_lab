"""CSV + Excel 共用分节表格解析。"""

from __future__ import annotations

from settings import SECTION_MARKERS
from ..model import Section, Table


def _first_non_empty(cells: list[str]) -> str:
    """取第一个非空单元格。"""
    return next((cell.strip() for cell in cells if cell and cell.strip()), "")


def parse_sectioned_rows(rows: list[list[str]]) -> Table:
    """解析分节表格。

    - 找第一个 `No. / name` 表头行；
    - 跳过空行；
    - 「写真」「グラフ」分节标记不当数据行；
    - `csv.reader` 上游已处理字段内逗号；
    - 行字段数对齐 headers。
    """
    header_index: int | None = None
    start_col = 0

    for index, row in enumerate(rows):
        cells = [str(cell).strip() if cell is not None else "" for cell in row]
        first = _first_non_empty(cells)
        if first.lower().rstrip(".") == "no" and any(cell.lower() == "name" for cell in cells):
            header_index = index
            start_col = next(i for i, cell in enumerate(cells) if cell)
            break

    if header_index is None:
        return Table(headers=[], rows=[], sections=[], error="未找到表头行（No. / name）")

    header_cells = [str(cell).strip() if cell is not None else "" for cell in rows[header_index]][start_col:]
    headers = [cell or f"col_{i + 1}" for i, cell in enumerate(header_cells)]
    width = len(headers)

    data_rows: list[list[str]] = []
    sections: list[Section] = []

    for row in rows[header_index + 1 :]:
        cells = [str(cell).strip() if cell is not None else "" for cell in row]
        first = _first_non_empty(cells)
        if first in SECTION_MARKERS:
            sections.append(Section(name=first, after_row=len(data_rows)))
            continue
        if not first:
            continue
        values = cells[start_col:]
        values = (values + [""] * width)[:width]
        data_rows.append(values)

    return Table(headers=headers, rows=data_rows, sections=sections, error=None)
