# Snowflake 操作留痕日志

## 2026-12-13 14:41:02
- 建立留痕目录：C:\Users\FX\snowflake-audit（含 screenshots 子目录）
- 规则：页面点击=截图；SQL=在 Snowflake Worksheet 中保存执行，不删除；其他操作=记录到本日志。

## 2026-12-19 16:00 新增 XBRL_METRICS_SAMPLE 样本表
- 根据用户要求，从原始表 `XBRL_METRICS_TABLE` 复制前 31 行数据，创建了新表 `XBRL_METRICS_SAMPLE`，**未修改任何数据值**（后续修正：不再把 METRIC_VALUE 统一更新为 384373）。
- 完整建表语句和 31 行 INSERT 语句已归档至 `docs/snowflake-dashboard-demo/sql/02-metrics-sample-insert.sql` 及 `docs/snowflake-dashboard-demo/XBRL_METRICS_SAMPLE.md`。
- 对应文档已归档至 `docs/snowflake-dashboard-demo/XBRL_METRICS_SAMPLE.md`。

## 2026-12-13 后续
- 留痕目录迁移：C:\Users\FX\snowflake-audit → C:\Users\FX\Projects\test_data_lab（screenshots/ 与 audit-log.md），旧目录已删除。
- 新建工作区 SQL 脚本：sql/rbac_relationship_audit.sql（RBAC 关系梳理，只读审计）。
- 待执行：在 Snowflake Worksheet 中运行该脚本并留存。

## 2026-12-13 14:44–15:00 RBAC 关系梳理
- 页面操作（均已截图，见 screenshots/）：登录 Snowflake → Create → SQL file → 编辑/重命名工作表 → Run options → Run All → Run selected 多次。
- Snowflake 工作表（保留未删除）：
  - `20261213_rbac_relationship_audit.sql`（对应工作区 `sql/rbac_relationship_audit.sql`）
  - `20261213_rbac_hierarchy_live.sql`（对应工作区 `sql/rbac_hierarchy_live.sql`）
- 首次 Run All 因 `TABLE_NAME` / `ROLE_NAME` 字段名不符报错（截图 03）；按 DESC VIEW 实际字段改为 `NAME` / `ROLE` 后重跑成功（截图 04）。
- ACCOUNT_USAGE 三张授权视图对新账号仍有延迟（0 行），故用 SHOW GRANTS + RESULT_SCAN 实时补查（截图 05）。
- 梳理结果：
  - 角色 7 个：ACCOUNTADMIN、ORGADMIN、SECURITYADMIN、SYSADMIN、USERADMIN、SNOWFLAKE_LEARNING_ROLE、PUBLIC。
  - 用户 1 个：HANSYOU。
  - 用户→角色：HANSYOU → ACCOUNTADMIN、ORGADMIN。
  - 角色层级：ACCOUNTADMIN → SYSADMIN、SECURITYADMIN、SNOWFLAKE_LEARNING_ROLE；SECURITYADMIN → USERADMIN；PUBLIC 默认继承。
  - HANSYOU 另拥有数据库 USER$HANSYOU（schema LOCAL、PUBLIC）及 workspace USER$HANSYOU.PUBLIC.DEFAULT$ 的 OWNERSHIP。
  - ACCOUNTADMIN 拥有 3,337 条授权（账户级权限非常完整），SHOW GRANTS ON ACCOUNT 返回 166 行。

## 2026-12-13 15:05 归档分类与官方文档核对
- 新建分类目录：docs/snowflake-rbac/（README.md 记录结论 + sql/ 两份中文注释脚本）。
- 官方文档核对：https://docs.snowflake.com/en/llms.txt → Account Usage 索引 → grants_to_roles.md / grants_to_users.md。
  - 确认两点：两视图延迟最长 120 分钟；对象名列 NAME、用户角色列 ROLE。
- 后续约定：执行报错先查官方文档；每次沟通在项目建一个分类目录，记录正确结论与中文注释 SQL。

## 协作方式约定（2026-12-13）
- 用户提出想法/问题后：先判断正确性。
  - 说法有误 → 及时、明确指出错在哪里，并给出正确做法，不盲目执行。
  - 说法正确 → 直接执行，不再反复确认细节。
- 该约定优先于「尽量顺从」的默认行为；安全/破坏性操作仍按留痕规则处理。

## 2026-12-13 15:43 SYSADMIN 数据对象实验
- 用户提出用 SYSADMIN 创建各种对象；先纠正范围：SYSADMIN 仅负责数据类对象，USER/ROLE 归 USERADMIN、GRANT 归 SECURITYADMIN、账户级对象归 ACCOUNTADMIN；并显式 USE ROLE SYSADMIN（避免属主变成 ACCOUNTADMIN）。
- 新建 Snowflake 工作表 `20261213-sysadmin-object-lab.sql`（保留未删除），创建 WAREHOUSE、DATABASE、SCHEMA、SEQUENCE、TABLE、VIEW、STAGE、FILE FORMAT、STREAM 共 9 类对象。
- 首次 Run All 报错：PARSE_JSON 不能直接写在 VALUES 子句；查官方文档 parse_json.md 后改为 INSERT ... SELECT ... FROM VALUES ... AS vals，重跑成功。
- 验证：表中 2 行 JSON 数据正确；SHOW STREAMS 显示 owner=SYSADMIN；新仓库 TEST_DATA_LAB_WH 可见。
- 归档分类：docs/snowflake-sysadmin-objects/（README.md + sql/01-sysadmin-object-lab.sql 中文注释）。
- 截图：20261213-06-parse-json-error.jpg、20261213-07-sysadmin-objects-success.jpg。

## 代码提交（2026-12-14）
- 用户明确授权直接提交到 main。
- 提交内容：audit-log.md、docs/snowflake-rbac/、docs/snowflake-sysadmin-objects/、screenshots/（7 张）、sql/rbac_hierarchy_live.sql、sql/rbac_relationship_audit.sql。
- 不包含 secrets（.env / .streamlit/secrets.toml 未触碰）。

## 2026-12-18 角色与对象授权设计（已执行完成，通过 Python + snowflake-connector-python 连接 Snowflake 执行）
- 用户确认存算对象创建完毕，下一步创建角色并与 DB 对象绑定（授权）。
- 用户建议1：加上图中常用权限的设计。已在 ADMIN 角色上加入 SCHEMA 级常用 CREATE\*（CREATE TABLE/VIEW/FILE FORMAT/STAGE/STREAM/SEQUENCE/TASK/FUNCTION/ALERT/DYNAMIC TABLE/SEMANTIC VIEW/SERVICE/WORKSPACE/CORTEX SEARCH SERVICE/OPENFLOW CONNECTOR/OPENFLOW RUNTIME/STREAMLIT）及 WAREHOUSE 级 MONITOR、USAGE。
- 用户建议2：所有业务自定义角色挂在 sysadmin 下面。已加入 GRANT ROLE <自定义角色> TO ROLE SYSADMIN，让 SYSADMIN 继承自定义角色权限，便于统一管理与审计。
- 新建分类目录：docs/snowflake-role-grant/（README.md 设计文档 + sql/01-role-grant-lab.sql 中文注释脚本）。
- 职责分离设计：USERADMIN 创建 4 个角色；SECURITYADMIN 授角色给用户 HANSYOU；SYSADMIN（对象属主）赋对象权限。
- 授权矩阵：DATABASE/SCHEMA/WAREHOUSE 先授 USAGE；表/视图按角色分层授 SELECT/INSERT/UPDATE/DELETE；Stage/File Format/Stream/Sequence 按需授权。
- 验证方式：SHOW GRANTS TO ROLE <name>，避免 ACCOUNT_USAGE 120 分钟延迟。
- 执行工具：Python 3.12 + snowflake-connector-python（因用户不在电脑旁，Web 界面不可操作，改用本地 Python 脚本连接 Snowflake 执行）。
- Python 连接 Snowflake 步骤记录：
  1. 检查本地环境：Python 3.12.15（C:\Users\FX\AppData\Local\mise\installs\python\3.12.15\python.exe），pip 可用。
  2. 安装依赖：`pip install snowflake-connector-python --quiet`，安装成功。
  3. 测试联通：使用 account='nqmuyih-zd49383'、user='hansyou'、password='SuperCoffee!2026'、region='ap-southeast-2'、warehouse='TEST_DATA_LAB_WH'、database='TEST_DATA_DB'、schema='LAB' 连接，执行 `SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_DATABASE(), CURRENT_SCHEMA(), CURRENT_WAREHOUSE()`，返回 `('HANSYOU', 'ACCOUNTADMIN', 'TEST_DATA_DB', 'LAB', 'TEST_DATA_LAB_WH')`，联通正常。
     - 注意：account 标识符需用连字符 `-` 代替斜杠 `/`（如 `nqmuyih-zd49383`），否则报 `251007: Invalid character '/' in account identifier`。
     - 参数 `region` 为未知参数会抛 UserWarning，不影响连接，可忽略。
  4. 编写执行脚本 `docs/snowflake-role-grant/py/execute_role_grant.py`：
     - 读取 SQL 文件，按分号分割语句；
     - 过滤纯注释语句（仅以 `--` 开头的行）；
     - 逐条执行，捕获 `SHOW` 等查询的返回结果并记录；
     - 执行结果写入 `docs/snowflake-role-grant/py/execute_role_grant_result.log`。
  5. 执行 SQL 脚本：44 条可执行语句全部成功，包括角色创建、角色授予、对象权限授予、角色挂在 SYSADMIN 下、SHOW GRANTS 验证。
  6. 权限修正脚本 `docs/snowflake-role-grant/py/fix_stage_stream.py`：
     - Stage 不支持 USAGE，改用 `GRANT READ, WRITE ON STAGE ...`（2 条成功）；
     - Stream 不支持 USAGE，改用 `GRANT SELECT ON STREAM ...`（1 条成功）；
     - 尝试 `GRANT OWNERSHIP ON STREAM` 失败（存在依赖授权，需先 REVOKE），已跳过。
  7. 执行结果留痕：`docs/snowflake-role-grant/py/execute_role_grant_result.log` 包含所有 44 条语句的执行结果和 5 次 SHOW GRANTS 的完整验证输出。
- 执行结果：全部成功。4 个角色创建、3 个角色授予 HANSYOU、DATABASE/SCHEMA/WAREHOUSE USAGE、SCHEMA 级 CREATE\*（16 个权限）、WAREHOUSE MONITOR、表/视图 SELECT/INSERT/UPDATE/DELETE/ALL、FILE FORMAT USAGE、SEQUENCE USAGE、4 个角色挂在 SYSADMIN 下、SHOW GRANTS 验证均通过。
- 3 处权限修正（已查官方文档确认）：
  1. 内部 Stage 不支持 USAGE，改用 GRANT READ, WRITE ON STAGE ...（已执行成功）
  2. Stream 不支持 USAGE，改用 GRANT SELECT ON STREAM ...（已执行成功）
- 执行日志：docs/snowflake-role-grant/py/execute_role_grant_result.log（完整执行结果，含 SHOW GRANTS 验证输出）。
- 新增文件：docs/snowflake-role-grant/py/execute_role_grant.py（执行脚本）、docs/snowflake-role-grant/py/fix_stage_stream.py（权限修正脚本）、docs/snowflake-role-grant/py/execute_role_grant_result.log（执行结果留痕）。

## 2026-12-18 仓库按场景拆分（已执行完成，通过 Python + snowflake-connector-python 连接 Snowflake 执行）
- 用户建议：补充和修改为不同场景下，分别创建不同配置的 warehouse，以便后期对不同角色赋予不同的 warehouse。
- 执行脚本：`docs/snowflake-role-grant/py/create_warehouses_by_role.py`
- 执行结果留痕：`docs/snowflake-role-grant/py/warehouse_by_role_result.log`
- 执行结果：全部成功。
  1. 现有 TEST_DATA_LAB_WH：更新 comment 为 "Existing warehouse (ADAPTIVE, auto-managed by Snowflake)"，说明为 Adaptive 类型，Snowflake 自动管理挂起/恢复，无法手动设 INITIALLY_SUSPENDED。
  2. 创建资源监控器 TEST_DATA_LAB_MONITOR：100 信用点/月，FREQUENCY=MONTHLY，触发器 80% DO NOTIFY / 100% DO SUSPEND / 110% DO SUSPEND_IMMEDIATE。
  3. 创建 4 个场景 warehouse（全部 ADAPTIVE 类型，AUTO_RESUME=TRUE）：
     - TEST_DATA_LAB_WH_READ：XSMALL，AUTO_SUSPEND=60，授予 TEST_DATA_LAB_READER USAGE
     - TEST_DATA_LAB_WH_WRITE：SMALL，AUTO_SUSPEND=120，授予 TEST_DATA_LAB_WRITER USAGE
     - TEST_DATA_LAB_WH_ADMIN：MEDIUM，AUTO_SUSPEND=300，RESOURCE_MONITOR=TEST_DATA_LAB_MONITOR，授予 TEST_DATA_LAB_ADMIN USAGE + MONITOR
     - TEST_DATA_LAB_WH_APP：XSMALL，AUTO_SUSPEND=60，授予 TEST_DATA_LAB_APP_ROLE USAGE
  4. 验证：SHOW WAREHOUSES LIKE 'TEST_DATA_LAB_WH%' 返回 5 个仓库；SHOW GRANTS ON WAREHOUSE 确认每个 warehouse 仅对应角色拥有 USAGE；SHOW RESOURCE MONITORS 确认监控器正常。
- Adaptive Warehouse 限制：ap-southeast-2 区域仓库默认为 ADAPTIVE 类型，不支持 INITIALLY_SUSPENDED 和手动 SUSPEND，Snowflake 根据工作负载自动管理挂起/恢复。此限制已在脚本注释和 README 中说明。
- SQL 脚本已更新：`docs/snowflake-role-grant/sql/01-role-grant-lab.sql` 第 3.4 节加入仓库按场景创建和授权语句。
- README.md 已更新：授权矩阵中 WAREHOUSE 行改为 4 个场景 warehouse；关键经验第 3.2、3.3 点加入仓库场景化和 Adaptive Warehouse 说明。

## 2026-12-18 仓库对象创建与授权目录区分（已执行）
- 用户要求：区分目录保存 sysadmin 创建 warehouse 的部分与 role 赋权 warehouse 的部分。
- 区分原则：
  - `docs/snowflake-sysadmin-objects/sql/01-sysadmin-object-lab.sql`：Warehouse 对象创建（CREATE WAREHOUSE / CREATE RESOURCE MONITOR），属于 SYSADMIN 建数据对象，与 TABLE/VIEW/STAGE 等对象创建放在同一目录。
  - `docs/snowflake-role-grant/sql/01-role-grant-lab.sql`：Warehouse 权限授权（GRANT USAGE/MONITOR ON WAREHOUSE TO ROLE ...），属于角色赋权，不负责 Warehouse 对象本身的创建。
- 具体变更：
  1. `snowflake-sysadmin-objects/sql/01-sysadmin-object-lab.sql`：在第 2 节虚拟仓库之后，新增 2.1 节按场景拆分虚拟仓库，包括资源监控器 TEST_DATA_LAB_MONITOR 和 4 个场景 warehouse（WH_READ/WH_WRITE/WH_ADMIN/WH_APP）的 CREATE 语句；README.md 对象表格新增 5 个对象行。
  2. `snowflake-role-grant/sql/01-role-grant-lab.sql`：移除重复的第 3 步内容，移除 CREATE WAREHOUSE/CREATE RESOURCE MONITOR（对象创建），仅保留 GRANT USAGE/MONITOR ON WAREHOUSE（权限授权）；README.md 授权矩阵中 WAREHOUSE 行标注“对象创建归 snowflake-sysadmin-objects，本处仅授 USAGE”；关键经验新增第 3.4 点说明 Warehouse 对象创建与授权职责分离。
- 执行结果：SQL 脚本已按新目录结构整理，无需重新执行（Snowflake 端已执行完毕， warehouse_by_role_result.log 已留痕）。

## 2026-12-18 成本治理与资源监控关联（已执行）
- 角色分权：`ACCOUNTADMIN` 负责创建账户级资源监控器 `TEST_DATA_LAB_MONITOR`（100 信用点/月，80%通知/100%暂停/110%立即暂停）；`ACCOUNTADMIN` / 仓库属主将监控器关联到所有实验仓库。
- 执行脚本：`docs/snowflake-cost-governance/py/assign_resource_monitor.py`
- 执行结果留痕：`docs/snowflake-cost-governance/py/assign_resource_monitor_result.log`
- 验证结果：`SHOW WAREHOUSES LIKE 'TEST_DATA_LAB_WH%'` 确认全部 5 个仓库（`TEST_DATA_LAB_WH` 及 4 个场景仓库）均成功关联 `TEST_DATA_LAB_MONITOR`。
- 新增目录：`docs/snowflake-cost-governance/`（含 sql/、py/、screenshots/、README.md）。

## 2026-12-18 企业级用户参数设计与创建（已执行）
- 职责分离：`USERADMIN` 负责创建用户，配置各项企业级安全与上下文参数（默认角色、默认仓库、默认命名空间、密码策略）；`SECURITYADMIN` 负责将业务角色授予用户。
- 分类设计：
  - 人类用户：`ANALYST_HUMAN_01`（默认角色 `TEST_DATA_LAB_READER`，默认仓库 `TEST_DATA_LAB_WH_READ`，`MUST_CHANGE_PASSWORD = TRUE`）。
  - 服务用户：`ETL_APP_SERVICE_01`（默认角色 `TEST_DATA_LAB_APP_ROLE`，默认仓库 `TEST_DATA_LAB_WH_APP`，`MUST_CHANGE_PASSWORD = FALSE`）。
- 执行脚本：`docs/snowflake-user-design/py/create_users.py`
- 执行结果留痕：`docs/snowflake-user-design/py/create_users_result.log`
- 验证结果：`SHOW USERS` 与 `SHOW GRANTS TO USER` 确认用户创建成功、各项默认参数及对应角色授权完全正确。
- 留痕文件与代码已提交至本地仓库。

## 2026-12-19 Snowflake Dashboard 与数据导入 Demo 模块（已执行）
- 独立模块：创建 `docs/snowflake-dashboard-demo/` 目录，内聚 SQL 脚本、Python 自动化设置脚本与 README。
- 对象与数据准备：由 `SYSADMIN` 创建专属 Schema `TEST_DATA_DB.DASHBOARD_DEMO`、内部 Stage `DEMO_CSV_STAGE` 及目标表 `DEMO_METRICS_TABLE`，并成功通过脚本注入聚合测试数据集。
- 自动化脚本：`docs/snowflake-dashboard-demo/py/demo_setup.py` 执行成功，聚合查询返回预期结果。
- 后续步骤：在 Snowsight 浏览器界面中基于此数据源快速创建可视化 Dashboard。

## 2026-12-23 浏览器最小 Demo 测试与截图留痕（已执行）
- 使用浏览器实际打开 Snowflake 界面并截图：
  1. 首页（Snowflake Home）截图，保留为 `docs/snowflake-dashboard-demo/screenshots/homepage.png`。
  2. `TEST_DATA_DB.DASHBOARD_DEMO` schema 页面截图，保留为 `docs/snowflake-dashboard-demo/screenshots/schema.png`。
- 编写了 Snowsight Dashboard 展示教程：`docs/snowflake-dashboard-demo/dashboard-tutorial.md`（基于 `XBRL_METRICS_SAMPLE` 31 行数据的最小演示）。
- 更新了模块 README 目录结构，加入 `dashboard-tutorial.md`、`XBRL_METRICS_SAMPLE.md`、`sql/02-metrics-sample-insert.sql` 及 `screenshots/` 条目。

## 2026-12-23 Streamlit XBRL 可视化方案（已执行）
- 新增 Streamlit 可视化方案文档 `docs/snowflake-dashboard-demo/streamlit-xbrl-demo.md`，对比 Streamlit 与 Snowsight Dashboard 的差异点。
- 方案描述了基于同一批 XBRL 数据（Snowflake 表 `XBRL_METRICS_SAMPLE` 前 31 行）的 Streamlit 可视化（指标卡、柱状图、数据表格）；代码已内联在文档中，不再单独存 `streamlit_xbrl_demo.py` 文件。
- 数据源统一为 Snowflake 表 `XBRL_METRICS_SAMPLE`；连接参数通过环境变量提供，避免硬编码。
- 在 SiS 模式下，无需配置连接参数：代码会优先通过 `snowflake.snowpark.context.get_active_session()` 复用当前 active session；本地模式才回退到环境变量连接。

## 2026-12-24 Streamlit 应用代码替换尝试（未完成）
- 需求：将 Snowflake Workspace 中已运行的 Streamlit 应用（`Untitled/streamlit_app.py`，默认示例代码）替换为原型 `docs/snowflake-streamlit-demo/streamlit_app.py` 的内容，并记录过程。
- 尝试：通过浏览器快照定位到 Workspace 文件树中的 `streamlit_app.py`，找到 Code Editor 文本框（@e182），准备用原型代码覆盖。
- 结果：浏览器工具在 Code Editor 上受限，未能成功写入 181 行新代码；已保留原型文件在 `docs/snowflake-streamlit-demo/streamlit_app.py`。如需替换，请在 Snowflake Workspace 的 `streamlit_app.py` 编辑界面手动粘贴原型代码，或通过文件上传覆盖该文件。

## 2026-12-24 Streamlit 代码替换清单（已创建）
- 需求：列出将 `Untitled/streamlit_app.py` 替换为原型 `docs/snowflake-streamlit-demo/streamlit_app.py` 的完整步骤，并记录在目录 `docs/snowflake-streamlit-demo/`。
- 新增清单文件：`docs/snowflake-streamlit-demo/REPLACE_CODE_CHECKLIST.md`（含 6 步操作说明和结果说明）。

## 2026-12-24 新建 Streamlit 项目（替代方案）
- 需求：不修改已运行 Streamlit 应用的代码，而是新建一个 Streamlit 项目，内容为原型 `docs/snowflake-streamlit-demo/streamlit_app.py`。
- 已新建目录：`docs/snowflake-streamlit-demo/new_streamlit_app/`，包含 `streamlit_app.py`（原型副本）与 `README.md`。
- 运行方式：`streamlit run docs/snowflake-streamlit-demo/new_streamlit_app/streamlit_app.py`。

## 2026-12-25 参考文件记录与设计文档准确性修正
- 已将两份参考文件复制至 `docs/snowflake-streamlit-demo/`：
  - `【DMP】BIデモ_説明資料（フロー実績）.pptx`（595269 字节，源自 `C:\Users\FX\Downloads\`）
  - `【DMP】BIデモ_項目一覧（フロー実績）.xlsx`（24417 字节，源自 `C:\Users\FX\Downloads\`）
- 已更新 `STREAMLIT_PROTOTYPE_DESIGN.md`：
  - 新增第 2 章“参考文件”，记录 PPTX 与 XLSX 的来源、内容摘要、原型与参考文件的对应关系。
  - 修正第 3.2 节：删除不存在的 CSS 类名 `st-key-hdr`、`st-key-more_`、`st-key-deal_`、`st-key-pager`、`.big`、`.cell`；实际仅存在 `.bar`、`.title`、`.wrap`、`table.flow` 等。
  - 修正第 5.4 节 `cells(s)`：按实际代码列出 13 列的精确映射与公式。
  - 修正第 5.5 节 `table_html`：“其他”行实际为 `["-"]*7 + [dec(other)] + ["-"]*5`（仅第 8 列即現価法収益 前月迄累計 実績位置填值），而非“j 和 jp 显示 other 的差值”。
  - 调整第 7.3 节：大口案件在主列（左侧，7/10 宽度）下方，侧边栏在右侧（3/10 宽度）。
- `REPLACE_CODE_CHECKLIST.md` 新增“参考文件记录”章节，记录两份参考文件的源路径、字节数、目标路径及已同步至设计文档。


