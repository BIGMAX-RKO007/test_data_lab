"""Excel 解析。"""

from __future__ import annotations

import io

import openpyxl

from settings import XLSX_NAME
from ..model import ExcelDoc, Sheet
from .tables import parse_sectioned_rows


def parse_excel(raw: bytes, name: str = XLSX_NAME) -> ExcelDoc:
    """bytes → ExcelDoc；openpyxl data_only；记录图表类型，不渲染图表。"""
    del name
    workbook = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
    sheets: dict[str, Sheet] = {}

    for worksheet in workbook.worksheets:
        rows = [
            ["" if value is None else str(value) for value in row]
            for row in worksheet.iter_rows(values_only=True)
        ]
        table = parse_sectioned_rows(rows)
        sheets[worksheet.title] = Sheet(
            title=worksheet.title,
            headers=table.headers,
            rows=table.rows,
            sections=table.sections,
            max_row=worksheet.max_row,
            max_column=worksheet.max_column,
            images=len(worksheet._images),
            charts=[type(chart).__name__ for chart in worksheet._charts],
            error=table.error,
        )

    return ExcelDoc(raw=raw, sheets=sheets)
