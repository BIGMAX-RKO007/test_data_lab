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

## 参考文件记录

- 参考 PPTX：`C:\Users\FX\Downloads\【DMP】BIデモ_説明資料（フロー実績）.pptx`（595269 字节），原型画面结构、示例数据及交互设计的参考来源。
- 参考 XLSX：`C:\Users\FX\Downloads\【DMP】BIデモ_項目一覧（フロー実績）.xlsx`（24417 字节），原型所有表头、列映射、指标定义的参考来源。
- 两份参考文件已复制至项目目录：`docs/snowflake-streamlit-demo/【DMP】BIデモ_説明資料（フロー実績）.pptx` 与 `docs/snowflake-streamlit-demo/【DMP】BIデモ_項目一覧（フロー実績）.xlsx`。
- 参考文件信息已同步至设计文档 `STREAMLIT_PROTOTYPE_DESIGN.md` 第 2 章。
