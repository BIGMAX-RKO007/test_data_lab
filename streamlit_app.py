"""Test Data Lab：多格式非结构化数据实验台。

薄 Streamlit 入口。架构：source → transform → view。
同一份 test_data；CSV / Excel / PDF / Excel-HTML 解析与还原对比。
本地模式读取 data/；SiS 模式通过 SnowflakeFile 读取 Snowflake Stage。
"""

from __future__ import annotations

# 薄入口：真正的 app wiring 在 app.py；业务逻辑在 test_data_lab.transform；展示在 test_data_lab.view。
from app import main

# Streamlit 运行 streamlit_app.py 时执行；SiS main_file 也仍是 streamlit_app.py。
main()
