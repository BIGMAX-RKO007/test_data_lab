你说得对，这些代号不符合见名知意。`a`、`c`、`m`、`n`、`o` 是照搬效果图表头下面的列标号，其余是我随手缩写的，读代码的人根本看不出意思。

| 现在 | 建议改名 | 含义 |
|---|---|---|
| `a` | `contract_prev_act` | 上月资金成约实绩 |
| `ap` | `contract_prev_plan` | 上月资金成约计划 |
| `c` | `contract_ytd_act` | 累计资金成约实绩 |
| `cp` | `contract_ytd_plan` | 累计资金成约计划 |
| `h` | `contract_half_plan` | 上期资金成约计划 |
| `j` | `revenue_ytd_act` | 累计現価法収益实绩 |
| `jp` | `revenue_ytd_plan` | 累计現価法収益计划 |
| `jh` | `revenue_half_plan` | 上期現価法収益计划 |
| `w` | `fee_ytd_act` | 累计手续费实绩（口銭率分子） |
| `wp` | `fee_ytd_plan` | 累计手续费计划 |
| `m` | `contract_cur_ab` | 当月確度AB金额 |
| `n` | `contract_cur_plan` | 当月资金成约计划 |
| `o` | `contract_ly_act` | 去年同月资金成约实绩 |

命名规则是“指标_期间_种类”：`act` 实绩，`plan` 计划，`ytd` 本年度累计，`ly` 去年。

改名要同时动 `config.py`、`services.py`、`data_access.py`（SQL 的别名）和 `dummy_data.py`，漏一处就会报错。要我统一改好，并在 `config.py` 里给每项加上中文注释吗？
