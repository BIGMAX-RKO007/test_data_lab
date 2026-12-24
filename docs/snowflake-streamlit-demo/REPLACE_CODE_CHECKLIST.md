# Streamlit 应用代码替换清单（基于原型 docs/snowflake-streamlit-demo/streamlit_app.py）

目标：将 Snowflake Workspace（SiS）中已运行的 Streamlit 应用（`Untitled/streamlit_app.py`）的代码替换为原型 `docs/snowflake-streamlit-demo/streamlit_app.py` 的内容。

## 步骤

1. 打开 Snowflake 工作区页面（URL 示例：`https://app.snowflake.com/nqmuyih/zd49383/#/workspaces/...`）。
2. 在 Workspace 文件树中找到 `streamlit_app.py`。
3. 在右侧 Code Editor 中，用 `docs/snowflake-streamlit-demo/streamlit_app.py` 的内容覆盖编辑器内容（替换为“月次フロー実績速报”原型代码）。
4. 点击编辑器右上角的 **Run**（或 **Deploy**）按钮，使 Streamlit 应用重新加载。
5. 在浏览器中刷新 Streamlit 页面（或重新打开 iframe），确认页面显示“月次フロー実績速报”标题及对应内容。
6. 如需验证，可运行 `streamlit run docs/snowflake-streamlit-demo/streamlit_app.py` 在本地查看原型效果（可选）。

替代方案：新建 Streamlit 项目
- 已新建 `docs/snowflake-streamlit-demo/new_streamlit_app/`，内容为原型 `streamlit_app.py` 的副本。
- 运行方式：`streamlit run docs/snowflake-streamlit-demo/new_streamlit_app/streamlit_app.py`。

## 记录

- 2026-12-24：已尝试通过浏览器 Code Editor 批量替换代码，但工具受限，未能成功写入 181 行新代码。
- 当前状态：Workspace 中的 `streamlit_app.py` 仍为 Snowflake 默认示例代码；原型文件保留在 `docs/snowflake-streamlit-demo/streamlit_app.py`。
- 如需按清单操作，请在 Snowflake Workspace 的 `streamlit_app.py` 编辑界面手动粘贴原型代码。
