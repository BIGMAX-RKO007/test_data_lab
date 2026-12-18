# 分类：SYSADMIN 数据对象实验（2026-12-13）

> 归档本次沟通的结论与 SQL。用户提出「用 SYSADMIN 创建各种对象」，已先纠正范围再执行。

## 1. 用户想法与纠正

**用户原话要点**：企业级工具权限应分明确；先使用 SYSADMIN 角色尝试创建各种对象并说明意义。

**判断：方向正确，但范围需纠正。**

- ✅ 正确部分：SYSADMIN 是 Snowflake 官方推荐的数据对象属主角色，适合创建仓库、库、Schema、表、视图、Stage、文件格式、序列、Stream 等。
- ❌ 需纠正：**不是所有对象都由 SYSADMIN 创建**：
  | 对象类别 | 正确角色 |
  | --- | --- |
  | 用户 / 角色 | `USERADMIN` |
  | 授权（GRANT） | `SECURITYADMIN` |
  | 网络策略 / 资源监控等账户级对象 | `ACCOUNTADMIN` |
- ⚠️ 账号当前登录的是 `ACCOUNTADMIN`（继承了 SYSADMIN），必须显式 `USE ROLE SYSADMIN`；否则对象属主会变成 ACCOUNTADMIN，违背分权原则。

## 2. 已正确执行并验证的结论

工作表 `20261213-sysadmin-object-lab.sql` Run All 成功，创建的对象如下：

| 对象 | 名称 | 意义 | 属主 |
| --- | --- | --- | --- |
| WAREHOUSE | `TEST_DATA_LAB_WH` | 虚拟计算仓库：提供查询/加载算力，空闲自动挂起（XSMALL, AUTO_SUSPEND=60）。不查询时基本不计费 | SYSADMIN |
| WAREHOUSE | `TEST_DATA_LAB_WH_READ` | 只读场景仓库（XSMALL，60 秒自动挂起），按场景拆分以实现成本与权限隔离 | SYSADMIN |
| WAREHOUSE | `TEST_DATA_LAB_WH_WRITE` | 读写场景仓库（SMALL，120 秒自动挂起），按场景拆分以实现成本与权限隔离 | SYSADMIN |
| WAREHOUSE | `TEST_DATA_LAB_WH_ADMIN` | 管理场景仓库（MEDIUM，300 秒自动挂起，关联资源监控器），按场景拆分以实现成本与权限隔离 | SYSADMIN |
| WAREHOUSE | `TEST_DATA_LAB_WH_APP` | 应用预留仓库（XSMALL，60 秒自动挂起），按场景拆分以实现成本与权限隔离 | SYSADMIN |
| RESOURCE MONITOR | `TEST_DATA_LAB_MONITOR` | 资源监控器：100 信用点/月，80%通知/100%暂停/110%立即暂停，用于 ADMIN 仓库成本治理 | ACCOUNTADMIN（创建） |
| DATABASE | `TEST_DATA_DB` | 数据库：顶层命名空间与权限容器 | SYSADMIN |
| SCHEMA | `TEST_DATA_DB.LAB` | Schema：库内对象组织单元，便于按项目隔离 | SYSADMIN |
| SEQUENCE | `EVENT_SEQ` | 序列：生成唯一递增编号，用作表主键默认值 | SYSADMIN |
| TABLE | `SAMPLE_EVENTS` | 表：结构化数据存储；`PAYLOAD VARIANT` 可存半结构化 JSON | SYSADMIN |
| VIEW | `V_SAMPLE_EVENTS` | 视图：不存数据的逻辑层，用于屏蔽复杂查询或敏感列 | SYSADMIN |
| STAGE | `LAB_STAGE` | 暂存区：指向云存储，文件先落这里再 `COPY INTO` 表 | SYSADMIN |
| FILE FORMAT | `CSV_LAB_FORMAT` | 文件格式：定义 staged 文件的解析规则（分隔符、跳表头、NULL 处理） | SYSADMIN |
| STREAM | `SAMPLE_EVENTS_STREAM` | 变更数据捕获（CDC）：记录表上的 INSERT/UPDATE/DELETE，供增量处理 | SYSADMIN |

验证结果：
- `SELECT * FROM SAMPLE_EVENTS` 返回 2 行，JSON 载荷正确落进 `VARIANT`（截图 07）。
- `SHOW STREAMS` 显示 `owner = SYSADMIN`（截图 07），证明 `USE ROLE SYSADMIN` 生效。
- `SHOW WAREHOUSES` 可见 `TEST_DATA_LAB_WH` 已创建并通过验证。
- `SHOW WAREHOUSES LIKE 'TEST_DATA_LAB_WH%'` 可见 5 个仓库（WH/WH_READ/WH_WRITE/WH_ADMIN/WH_APP），均由 SYSADMIN/ACCOUNTADMIN 拥有 OWNERSHIP。

## 3. 踩坑与修正（已查官方文档）

- 报错：`SQL compilation error: Invalid expression [PARSE_JSON(...)] in VALUES clause`（截图 06）。
- 原因：`PARSE_JSON` 不能直接写在 `VALUES` 子句中。
- 官方文档：<https://docs.snowflake.com/en/sql-reference/functions/parse_json.md>
  官方案例写法为 `INSERT INTO t SELECT column1, PARSE_JSON(column2) FROM VALUES (...) AS vals;`。
- 修正后 Run All 成功；脚本与截图均留痕，未删除。

- Warehouse 按场景拆分与 Adaptive 类型限制：
  - ap-southeast-2 区域仓库默认为 ADAPTIVE 类型，不支持 `INITIALLY_SUSPENDED` 和手动 `SUSPEND`，Snowflake 根据工作负载自动管理挂起/恢复。
  - 现有 `TEST_DATA_LAB_WH` 为 ADAPTIVE 类型，已更新 comment 标注。
  - 新建 4 个场景 warehouse（WH_READ/WH_WRITE/WH_ADMIN/WH_APP）也均为 ADAPTIVE 类型，已在脚本注释中说明。
  - WH_ADMIN 关联资源监控器 `TEST_DATA_LAB_MONITOR`（100 信用点/月，80%通知/100%暂停/110%立即暂停），用于成本治理。

## 4. 产出与留痕

| 类型 | 位置 |
| --- | --- |
| 中文注释 SQL（执行版） | `sql/01-sysadmin-object-lab.sql` |
| Python 执行脚本（Warehouse 对象创建） | `py/create_warehouses_by_role.py` |
| Python 查询脚本（Warehouse 状态检查） | `py/check_warehouses.py` |
| 执行结果留痕 | `py/warehouse_by_role_result.log` |
| Snowflake 工作表 | `20261213-sysadmin-object-lab.sql`（保留未删除） |
| 截图 | `../../screenshots/20261213-06-parse-json-error.jpg`、`20261213-07-sysadmin-objects-success.jpg` |
| 日志 | `../../audit-log.md` |
