"""Excel 导出 HTML 转换。资产读取注入；transform 不做 I/O。"""

from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Callable

from settings import HTML_ASSET_DIR, HTML_NAME
from ..model import HtmlDoc
from .decode import decode_text

AssetLoader = Callable[[str], bytes]


def build_html(raw: bytes, name: str = HTML_NAME, asset: AssetLoader | None = None) -> HtmlDoc:
    """bytes → HtmlDoc。

    - 解码 Big5/UTF-8；
    - 移除 `<script>` / `<link>`；
    - `<meta charset>`→utf-8；
    - 注入 `AssetLoader` 读取 CSS + `imageNNN.png`；
    - 图片转 base64 data URI；缺图不崩，输出 missing_images。
    """
    del name
    text, encoding = decode_text(raw)

    # 安全/还原：去跳转脚本；去外部样式链接；统一字符集。
    text = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.I | re.S)
    text = re.sub(r"<link\b[^>]*>", "", text, flags=re.I)
    text = re.sub(r"charset\s*=\s*[\"']?[^\"'\s>]+", "charset=utf-8", text, flags=re.I)

    if asset is not None:
        try:
            # 内联 Excel 导出的 stylesheet.css。
            css_bytes = asset(f"{HTML_ASSET_DIR}/stylesheet.css")
            css_text, _ = decode_text(css_bytes)
            text = text.replace("</head>", f"<style>{css_text}</style></head>", 1)
        except Exception:
            # CSS 缺失不影响 HTML 表格/图片展示；不静默业务数据错误。
            pass

    embedded: dict[str, str] = {}
    missing: dict[str, str] = {}

    def replace_src(match: re.Match) -> str:
        prefix, src = match.group(1), match.group(2)
        image_name = Path(src).name
        if not re.fullmatch(r"image\d+\.png", image_name, flags=re.I):
            return match.group(0)
        if image_name in missing:
            return match.group(0)
        if image_name not in embedded:
            if asset is None:
                missing[image_name] = "no AssetLoader provided"
                return match.group(0)
            try:
                image_bytes = asset(f"{HTML_ASSET_DIR}/{image_name}")
                embedded[image_name] = base64.b64encode(image_bytes).decode("ascii")
            except Exception as exc:
                missing[image_name] = f"{type(exc).__name__}: {exc}"
                return match.group(0)
        return f"{prefix}data:image/png;base64,{embedded[image_name]}"

    text = re.sub(r'(src\s*=\s*["\']?)([^"\'\s>]+)', replace_src, text, flags=re.I)

    return HtmlDoc(
        raw=raw,
        document=text,
        encoding=encoding,
        embedded_images=len(embedded),
        missing_images=sorted(missing),
        missing_details=missing,
    )
