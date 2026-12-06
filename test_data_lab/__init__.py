"""test_data_lab 包：source → transform → view。

- source：取数
- transform：纯转换到 model
- view：Streamlit 展示
- caching：st.cache_data / st.cache_resource
- errors：类型化错误
"""

from __future__ import annotations

__all__ = ["source", "transform", "view", "model", "caching", "errors"]
