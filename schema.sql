-- ============================================================
-- 财务 BP 管理口径差异分析 / 数据模型
-- 适用：SQLite（本地跑数）；迁 MySQL/PG 只需改 3 处类型与 AUTOINCREMENT
-- ============================================================

DROP TABLE IF EXISTS dim_dept;
CREATE TABLE dim_dept (
    dept_id      TEXT PRIMARY KEY,   -- 责任中心编码
    dept_name    TEXT NOT NULL,
    center_type  TEXT NOT NULL       -- revenue_center / cost_center / expense_center
);

-- 核心一层：源系统明细项 → 会计科目 → 管理口径
DROP TABLE IF EXISTS dim_account_map;
CREATE TABLE dim_account_map (
    item_id       TEXT PRIMARY KEY,
    item_name     TEXT NOT NULL,
    account_code  TEXT NOT NULL,     -- 会计科目编码（对得上的账）
    account_name  TEXT NOT NULL,
    fs_category   TEXT NOT NULL,     -- 收入 / 成本 / 费用（财务报表口径）
    mgmt_group    TEXT NOT NULL,     -- 营业收入 / 变动成本 / 可控固定费用 / 不可控固定费用（管理口径）
    controllable  INTEGER NOT NULL   -- 1 = 部门可负责；0 = 分摊/不可控
);

DROP TABLE IF EXISTS fact_detail;
CREATE TABLE fact_detail (
    detail_id   INTEGER PRIMARY KEY,
    scenario    TEXT NOT NULL,       -- budget / actual
    period      TEXT NOT NULL,       -- YYYY-MM
    dept_id     TEXT NOT NULL,
    dept_name   TEXT NOT NULL,
    item_id     TEXT NOT NULL,
    item_name   TEXT NOT NULL,
    item_type   TEXT NOT NULL,       -- revenue / variable_cost / fixed_cost
    qty         REAL NOT NULL,       -- 收入=销量；变动成本=成本数量；固定费用=驱动因子数量
    unit_price  REAL NOT NULL,       -- 收入=单价；变动成本=单位成本；固定费用=驱动因子单价
    amount      REAL NOT NULL,       -- qty × unit_price
    FOREIGN KEY (dept_id) REFERENCES dim_dept(dept_id),
    FOREIGN KEY (item_id) REFERENCES dim_account_map(item_id)
);

CREATE INDEX idx_fact_period ON fact_detail(period, scenario);
CREATE INDEX idx_fact_dept   ON fact_detail(dept_id, scenario);

-- ------------------------------------------------------------
-- 视图 1：预算 / 实际 对齐到管理口径（部门 × 月 × 管理口径）
-- ------------------------------------------------------------
DROP VIEW IF EXISTS v_mgmt_pnl;
CREATE VIEW v_mgmt_pnl AS
SELECT f.period,
       f.dept_id,
       f.dept_name,
       d.center_type,
       m.mgmt_group,
       m.controllable,
       ROUND(SUM(CASE WHEN f.scenario = 'budget' THEN f.amount END), 2) AS budget_amt,
       ROUND(SUM(CASE WHEN f.scenario = 'actual' THEN f.amount END), 2) AS actual_amt
FROM fact_detail f
JOIN dim_account_map m ON m.item_id = f.item_id
JOIN dim_dept        d ON d.dept_id = f.dept_id
GROUP BY f.period, f.dept_id, f.dept_name, d.center_type, m.mgmt_group, m.controllable;

-- ------------------------------------------------------------
-- 视图 2：差异（金额 / 百分比 / 有利不利），收入类"超预算"是好事，要换号
-- ------------------------------------------------------------
DROP VIEW IF EXISTS v_variance;
CREATE VIEW v_variance AS
SELECT period, dept_id, dept_name, center_type, mgmt_group, controllable,
       budget_amt, actual_amt,
       ROUND(actual_amt - budget_amt, 2) AS var_amt,
       CASE WHEN budget_amt = 0 THEN NULL
            ELSE ROUND((actual_amt - budget_amt) / budget_amt * 100, 2) END AS var_pct,
       CASE WHEN mgmt_group = '营业收入' THEN
                 CASE WHEN actual_amt >= budget_amt THEN 'favorable' ELSE 'unfavorable' END
            ELSE
                 CASE WHEN actual_amt <= budget_amt THEN 'favorable' ELSE 'unfavorable' END
       END AS variance_sign
FROM v_mgmt_pnl;

-- ------------------------------------------------------------
-- 视图 3：部门管理口径损益（边际贡献 → 可控利润），BP 月度例会用的一页
-- ------------------------------------------------------------
DROP VIEW IF EXISTS v_dept_contribution;
CREATE VIEW v_dept_contribution AS
SELECT period, dept_id, dept_name,
       ROUND(SUM(CASE WHEN mgmt_group = '营业收入'       THEN actual_amt END), 2) AS revenue_act,
       ROUND(SUM(CASE WHEN mgmt_group = '变动成本'       THEN actual_amt END), 2) AS var_cost_act,
       ROUND(SUM(CASE WHEN mgmt_group = '营业收入'       THEN actual_amt END)
           - SUM(CASE WHEN mgmt_group = '变动成本'       THEN actual_amt END), 2) AS contribution_act,
       ROUND(SUM(CASE WHEN mgmt_group = '可控固定费用'   THEN actual_amt END), 2) AS ctrl_fixed_act,
       ROUND(SUM(CASE WHEN mgmt_group = '不可控固定费用' THEN actual_amt END), 2) AS unctrl_fixed_act,
       ROUND(SUM(CASE WHEN mgmt_group = '营业收入'       THEN actual_amt END)
           - SUM(CASE WHEN mgmt_group = '变动成本'       THEN actual_amt END)
           - SUM(CASE WHEN mgmt_group = '可控固定费用'   THEN actual_amt END), 2) AS ctrl_profit_act
FROM v_mgmt_pnl
GROUP BY period, dept_id, dept_name;
