"""Test Data Lab: multi-format unstructured data lab.

Thin Streamlit entrypoint. Architecture: source → transform → view.
Same data; CSV / Excel / PDF / Excel-HTML parsing + restoration comparison.
Local mode reads data/; SiS reads a Snowflake Stage via SnowflakeFile.
"""

from __future__ import annotations

from app import main

main()
