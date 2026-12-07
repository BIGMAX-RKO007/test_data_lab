# test_data_lab agent rules

- 只调试/优化本 Streamlit 项目；不扩展无关功能，未要求不动 SiS/Box/docs。
- 上下文省 token：只读相关文件，用 `grep`/`read` 小范围，不 dump `.venv`/`data/`/`output`/`.git`/`node_modules`，不重读未改文件。
- 改动后只看 `git diff` + 相关测试；输出简短：结论、文件、验证；不复述 `README/plan`。
- 架构 `source→transform→view`：source 取数；transform 纯无 `st.*`/I/O；view 只渲染；`st.*` 收敛 app+view；缓存 `st.cache_data/resource`。
- `main_file=streamlit_app.py`；薄 `app.py`；改 `snowflake.yml artifacts` 才动 SiS。
- 不读/不输出/不提交 secrets；`.env` 未过滤但只占位；`.streamlit/secrets.toml` 忽略。
- 验证最小：`python -m compileall -q ...` + `python -m pytest -q`（相关时 `AppTest`）；失败不当完成。
- git 仅在要求时 commit/push；不直推 `main`。
