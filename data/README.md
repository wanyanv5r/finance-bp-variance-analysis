# 数据说明

本目录是**模拟数据**，用于演示与复现；不含任何真实企业信息。

| 文件 | 内容 | 关键字段 |
|---|---|---|
| `dim_dept.csv` | 责任中心维度 | dept_id, dept_name, center_type |
| `dim_account_map.csv` | 明细项 → 会计科目 → 管理口径 | item_id, account_code, mgmt_group, controllable |
| `fact_detail.csv` | 预算与实际明细 | scenario, period, dept_id, item_id, item_type, qty, unit_price, amount |

- `scenario`：`budget` / `actual`
- `item_type`：`revenue` / `variable_cost` / `fixed_cost`
- `amount` = `qty × unit_price`（收入侧 qty=销量、unit_price=单价；成本侧 qty=成本数量、unit_price=单位成本）

## 换成真实数据

1. 保持列名一致（列名就是接口），预算与实际各一套，用 `scenario` 区分；
2. 把真实科目填进 `dim_account_map.csv` 的 `item_id`（可与明细项同名）；
3. 重跑 `python fp_analysis.py`，SQL 视图与拆解逻辑不需要改。

数据由 `gen_data.py` 生成（固定随机种子 20261202），重跑会得到同一份数据。
