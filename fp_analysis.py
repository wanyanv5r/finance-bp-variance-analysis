# -*- coding: utf-8 -*-
"""财务 BP 月度差异分析主流程。

管线：口径映射校验 → 管理口径损益 → 收入(价/量/结构)与成本(价/效率/量)拆解
      → 异动侦测 → 一页结论

运行：python gen_data.py && python fp_analysis.py && python make_excel_report.py
输出：report/*.csv、report/BP_memo.md
"""
import json
import os
import sqlite3
import pandas as pd

from fp_core import decompose_revenue, decompose_cost, is_anomaly

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'data')
REPORT = os.path.join(BASE, 'report')
DB = os.path.join(BASE, 'bp.sqlite')
os.makedirs(REPORT, exist_ok=True)

THRESHOLD_AMT = 30.0      # 万元：绝对额阈值
THRESHOLD_PCT = 10.0      # %：偏差率阈值
TOP_N = 10


# ---------------------------------------------------------------- 0. 装载
def load():
    if os.path.exists(DB):
        os.remove(DB)
    con = sqlite3.connect(DB)
    with open(os.path.join(BASE, 'schema.sql'), encoding='utf-8') as f:
        con.executescript(f.read())                 # 先建表 + 视图
    for name in ('dim_dept', 'dim_account_map', 'fact_detail'):
        pd.read_csv(os.path.join(DATA, name + '.csv')) \
            .to_sql(name, con, if_exists='append', index=False)   # 再灌数
    con.commit()
    return con


# ---------------------------------------------------------------- 1. 口径校验
def check_mapping(con):
    q = """
    SELECT COUNT(*) AS n_total,
           SUM(CASE WHEN m.item_id IS NULL THEN 1 ELSE 0 END) AS n_unmapped,
           ROUND(SUM(f.amount), 2) AS amt_total
    FROM fact_detail f
    LEFT JOIN dim_account_map m ON m.item_id = f.item_id
    """
    return pd.read_sql(q, con).iloc[0]


# ---------------------------------------------------------------- 2. 管理口径损益
def mgmt_pnl(con):
    pnl = pd.read_sql('SELECT * FROM v_dept_contribution ORDER BY period, dept_name', con)
    pnl.to_csv(os.path.join(REPORT, 'mgmt_pnl_dept.csv'), index=False, encoding='utf-8-sig')
    return pnl


# ---------------------------------------------------------------- 3. 收入拆解
def revenue_decomp(con):
    df = pd.read_sql("""
        SELECT period, dept_id, dept_name, item_id, scenario,
               SUM(qty) AS qty, SUM(amount) AS amt
        FROM fact_detail
        WHERE item_type = 'revenue'
        GROUP BY period, dept_id, dept_name, item_id, scenario
    """, con)
    out = []
    for (period, dept_id, dept_name), g in df.groupby(['period', 'dept_id', 'dept_name']):
        items = []
        for _, gi in g.groupby('item_id'):
            b = gi[gi.scenario == 'budget']
            a = gi[gi.scenario == 'actual']
            if b.empty or a.empty:
                continue
            items.append(dict(q0=float(b.qty.iloc[0]), amt0=float(b.amt.iloc[0]),
                              q1=float(a.qty.iloc[0]), amt1=float(a.amt.iloc[0])))
        if not items:
            continue
        r = decompose_revenue(items)
        out.append(dict(period=period, dept_id=dept_id, dept_name=dept_name,
                        revenue_budget=round(sum(i['amt0'] for i in items), 2),
                        revenue_actual=round(sum(i['amt1'] for i in items), 2), **r))
    rev = pd.DataFrame(out)
    rev.to_csv(os.path.join(REPORT, 'revenue_decomp.csv'), index=False, encoding='utf-8-sig')
    return rev


# ---------------------------------------------------------------- 4. 成本拆解
def cost_decomp(con):
    rev = pd.read_sql("""
        SELECT period, dept_id,
               SUM(CASE WHEN scenario = 'budget' THEN qty END) AS sales_qty_0,
               SUM(CASE WHEN scenario = 'actual' THEN qty END) AS sales_qty_1
        FROM fact_detail WHERE item_type = 'revenue'
        GROUP BY period, dept_id
    """, con)
    cost = pd.read_sql("""
        SELECT period, dept_id, item_id, scenario,
               SUM(qty) AS qty, SUM(amount) AS amt
        FROM fact_detail WHERE item_type = 'variable_cost'
        GROUP BY period, dept_id, item_id, scenario
    """, con)
    out = []
    for (period, dept_id), g in cost.groupby(['period', 'dept_id']):
        rv = rev[(rev.period == period) & (rev.dept_id == dept_id)]
        if rv.empty:
            continue
        q0s, q1s = float(rv.sales_qty_0.iloc[0]), float(rv.sales_qty_1.iloc[0])
        items = []
        for _, gi in g.groupby('item_id'):
            b = gi[gi.scenario == 'budget']
            a = gi[gi.scenario == 'actual']
            if b.empty or a.empty:
                continue
            items.append(dict(q0=float(b.qty.iloc[0]), amt0=float(b.amt.iloc[0]),
                              q1=float(a.qty.iloc[0]), amt1=float(a.amt.iloc[0])))
        if not items:
            continue
        r = decompose_cost(items, q0s, q1s)
        out.append(dict(period=period, dept_id=dept_id,
                        cost_budget=round(sum(i['amt0'] for i in items), 2),
                        cost_actual=round(sum(i['amt1'] for i in items), 2), **r))
    cost_df = pd.DataFrame(out)
    cost_df.to_csv(os.path.join(REPORT, 'cost_decomp.csv'), index=False, encoding='utf-8-sig')
    return cost_df


# ---------------------------------------------------------------- 5. 异动侦测
def detect(con):
    v = pd.read_sql('SELECT * FROM v_variance', con)
    v = v[v.mgmt_group.isin(['营业收入', '变动成本', '可控固定费用'])].copy()
    v['abs_amt'] = v['var_amt'].abs()
    v['is_hit'] = [is_anomaly(a, p, THRESHOLD_AMT, THRESHOLD_PCT)
                   for a, p in zip(v.var_amt, v.var_pct)]
    hits = int(v['is_hit'].sum())
    total_pairs = int(len(v))
    hit = v[v['is_hit']].copy()

    # 连续两个月同向（且本月仍超绝对额阈值）
    piv = v.pivot_table(index=['dept_id', 'dept_name', 'mgmt_group'],
                        columns='period', values='var_amt', aggfunc='sum').reset_index()
    months = sorted(v.period.unique())
    two = set()
    for i in range(1, len(months)):
        prev, cur = months[i - 1], months[i]
        if prev not in piv.columns or cur not in piv.columns:
            continue
        for _, row in piv.iterrows():
            if row[prev] * row[cur] > 0 and abs(row[cur]) >= THRESHOLD_AMT:
                two.add((row.dept_id, row.mgmt_group, cur))
    hit['two_month'] = [1 if (r.dept_id, r.mgmt_group, r.period) in two else 0
                        for r in hit.itertuples()]

    hit = hit.sort_values('abs_amt', ascending=False)
    cols = ['period', 'dept_name', 'mgmt_group', 'budget_amt', 'actual_amt',
            'var_amt', 'var_pct', 'variance_sign', 'two_month', 'abs_amt']
    hit[cols].to_csv(os.path.join(REPORT, 'exceptions.csv'), index=False, encoding='utf-8-sig')
    return hit[cols], hits, total_pairs


# ---------------------------------------------------------------- 6. 一页结论
ACTIONS = {
    ('营业收入', 'unfavorable'): '拆到产品线确认是价格让利还是结构下移；若是主动冲量，需评估边际贡献是否被摊薄',
    ('营业收入', 'favorable'): '确认增量来自价格还是结构，判断可持续性后再决定是否上调后续预算',
    ('变动成本', 'unfavorable'): '区分单耗上升（效率差）与采购涨价（价差），前者找运营、后者找采购谈价',
    ('变动成本', 'favorable'): '核实是否为采购降价或单耗优化，确认后固化标准成本',
    ('可控固定费用', 'unfavorable'): '核对是否含一次性支出；非一次性部分纳入下轮滚动预算并要求压降计划',
    ('可控固定费用', 'favorable'): '确认是否为投入延迟，若是则提示下半年补投风险',
}


def memo(exc, pnl, rev, cost, hits, total_pairs):
    lines = ['# BP 月度差异分析 · 自动生成的一页结论', '',
             '> 数据为模拟数据（`gen_data.py` 生成），用于演示分析管线；替换 `data/fact_detail.csv` 后结论自动刷新。', '']
    rev_sum = pnl['revenue_act'].sum()
    cm = pnl['contribution_act'].sum()
    lines += ['## 1. 全盘口径', '',
              f"- 责任中心 {pnl['dept_id'].nunique()} 个，覆盖 {pnl['period'].nunique()} 个月；",
              f'- 收入合计 {rev_sum:,.0f} 万元，边际贡献 {cm:,.0f} 万元'
              f'（边际贡献率 {cm / rev_sum * 100:.1f}%），'
              f'可控利润 {pnl["ctrl_profit_act"].sum():,.0f} 万元；', '']

    lines += ['## 2. 收入偏差归因（按部门全年合计）', '',
              '| 部门 | 收入偏差 | 价格效应 | 数量效应 | 结构效应 | 残差 |',
              '|---|---:|---:|---:|---:|---:|']
    g = rev.groupby('dept_name')[['var_amt', 'price_effect', 'volume_effect',
                                  'mix_effect', 'residual']].sum().round(1)
    g['k'] = g['var_amt'].abs()
    for name, row in g.sort_values('k', ascending=False).head(3).iterrows():
        lines.append(f'| {name} | {row.var_amt:,.1f} | {row.price_effect:,.1f} | '
                     f'{row.volume_effect:,.1f} | {row.mix_effect:,.1f} | {row.residual:.2f} |')

    lines += ['', '## 3. 变动成本偏差归因（合计）', '',
              f"- 价差 {cost['price_effect'].sum():,.1f} 万元 / "
              f"效率差 {cost['efficiency_effect'].sum():,.1f} 万元 / "
              f"量差 {cost['volume_effect'].sum():,.1f} 万元；",
              f"- 三项合计与总差异的最大残差 {cost['residual'].abs().max():.4f} 万元（应≈0）。", '']

    lines += [f'## 4. 需重点关注（阈值：|差异|≥{THRESHOLD_AMT:g} 万元 或 偏差率≥{THRESHOLD_PCT:g}%）', '',
              f'共 {total_pairs} 个「部门×月×管理口径」组合，命中 {hits} 项，列出金额最大的 {TOP_N} 项：', '',
              '| 期间 | 部门 | 管理口径 | 预算 | 实际 | 差异 | 偏差率 | 性质 | 连续两月 |',
              '|---|---|---|---:|---:|---:|---:|---|---|']
    for r in exc.head(TOP_N).itertuples():
        lines.append(f'| {r.period} | {r.dept_name} | {r.mgmt_group} | {r.budget_amt:,.0f} | '
                     f'{r.actual_amt:,.0f} | {r.var_amt:,.0f} | {r.var_pct:.1f}% | '
                     f'{"有利" if r.variance_sign == "favorable" else "不利"} | '
                     f'{"是" if r.two_month else "否"} |')

    lines += ['', '## 5. 建议动作（按异动结构匹配）', '']
    for r in exc.head(3).itertuples():
        act = ACTIONS.get((r.mgmt_group, r.variance_sign),
                          '结合驱动因子定位到具体业务动作，明确责任人与时间点')
        lines.append(f'- **{r.period} {r.dept_name} · {r.mgmt_group}**（{r.var_amt:+,.0f} 万元）：{act}')
    lines.append('')
    with open(os.path.join(REPORT, 'BP_memo.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


def main():
    con = load()
    chk = check_mapping(con)
    assert (chk.n_unmapped or 0) == 0, '存在未映射明细项，管理损益会漏数'
    print('口径校验：明细 %d 行，未映射 %d 行，金额合计 %.2f 万元'
          % (chk.n_total, chk.n_unmapped or 0, chk.amt_total))

    pnl = mgmt_pnl(con)
    rev = revenue_decomp(con)
    cost = cost_decomp(con)
    exc, hits, pairs = detect(con)

    assert rev['residual'].abs().max() < 0.05, '收入拆解不守恒'
    assert cost['residual'].abs().max() < 0.05, '成本拆解不守恒'
    print('收入拆解残差最大值 %.4f / 成本拆解残差最大值 %.4f'
          % (rev['residual'].abs().max(), cost['residual'].abs().max()))

    memo(exc, pnl, rev, cost, hits, pairs)

    summary = dict(
        generated_at=pd.Timestamp.now().strftime('%Y-%m-%d %H:%M'),
        rows=int(chk.n_total), depts=int(pnl.dept_id.nunique()),
        months=int(pnl.period.nunique()), pairs=int(pairs), hits=int(hits),
        revenue_sum=round(float(pnl.revenue_act.sum()), 2),
        cm_sum=round(float(pnl.contribution_act.sum()), 2),
        cm_rate=round(float(pnl.contribution_act.sum() / pnl.revenue_act.sum()), 4),
        cp_sum=round(float(pnl.ctrl_profit_act.sum()), 2),
        rev_var=round(float(rev.var_amt.sum()), 2),
        rev_price=round(float(rev.price_effect.sum()), 2),
        rev_vol=round(float(rev.volume_effect.sum()), 2),
        rev_mix=round(float(rev.mix_effect.sum()), 2),
        rev_res=round(float(rev.residual.abs().max()), 4),
        cost_var=round(float(cost.var_amt.sum()), 2),
        cost_price=round(float(cost.price_effect.sum()), 2),
        cost_eff=round(float(cost.efficiency_effect.sum()), 2),
        cost_vol=round(float(cost.volume_effect.sum()), 2),
        cost_res=round(float(cost.residual.abs().max()), 4),
    )
    with open(os.path.join(REPORT, 'summary.json'), 'w', encoding='utf-8') as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    print('异动：%d / %d 组合命中阈值' % (hits, pairs))
    print('输出：', REPORT)
    con.close()


if __name__ == '__main__':
    main()
