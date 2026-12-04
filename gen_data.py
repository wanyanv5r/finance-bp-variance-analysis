# -*- coding: utf-8 -*-
"""生成示例数据（合成数据，仅用于跑通流程；上线时替换为真实账簿/预算数据）。

规模：6 个责任中心 × 12 个月 × (3 个收入项 + 4 个变动成本项 + 6 个固定费用项)
"""
import os, random
import pandas as pd

random.seed(20261202)
OUT = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(OUT, 'data'), exist_ok=True)

DEPTS = [
    ('D01', '华东大区', 'revenue_center'),
    ('D02', '华南大区', 'revenue_center'),
    ('D03', '北区大区', 'revenue_center'),
    ('D04', '线上事业部', 'revenue_center'),
    ('D05', '供应链中心', 'cost_center'),
    ('D06', '总部职能部门', 'expense_center'),
]
DEPTS = [d for d in DEPTS if d[0] != 'D04' or True]  # keep all

PRODUCTS = [('P1', '标准产品'), ('P2', '高毛利产品'), ('P3', '服务包')]
VAR_COST = [('C1', '标准产品物料'), ('C2', '高毛利产品物料'), ('C3', '服务交付人力'), ('C4', '物流运费')]
FIXED = [('F1', '人员薪酬'), ('F2', '市场推广'), ('F3', '房租物业'),
         ('F4', '差旅招待'), ('F5', 'IT 与软件'), ('F6', '其他行政')]

PERIODS = ['2026-%02d' % m for m in range(1, 13)]
random.seed(20261202)

dept_rows, acct_rows, det_rows = [], [], []
seq = 0

def add_detail(scenario, period, dept, item, item_name, itype, qty, unit_price, dept_name):
    global seq
    seq += 1
    det_rows.append(dict(detail_id=seq, scenario=scenario, period=period, dept_id=dept,
                         dept_name=dept_name, item_id=item, item_name=item_name,
                         item_type=itype, qty=round(qty, 2), unit_price=round(unit_price, 2),
                         amount=round(qty * unit_price, 2)))

for did, dname, ctype in DEPTS:
    dept_rows.append(dict(dept_id=did, dept_name=dname, center_type=ctype))

# 收入与变动成本：预算按量价给定，实际在预算基础上随机波动，并注入 3 个异常
for did, dname, ctype in DEPTS:
    if ctype != 'revenue_center':
        continue
    base_qty = {'D01': 5200, 'D02': 4100, 'D03': 3300, 'D04': 6100}[did]
    for pi, (pid, pname) in enumerate(PRODUCTS):
        base_price = {'P1': 0.62, 'P2': 1.15, 'P3': 0.35}[pid]  # 万元/单位
        q0 = base_qty * (1.0 - 0.22 * pi) / 12.0
        p0 = base_price
        for m, period in enumerate(PERIODS, start=1):
            season = 1.0 + 0.18 * (1 if m in (3, 9, 11) else 0) - 0.10 * (1 if m in (1, 2, 7) else 0)
            bq, bp = q0 * season, p0
            aq = bq * random.uniform(0.90, 1.10)
            ap = bp * random.uniform(0.97, 1.03)
            # 异常注入：D01 的 P2 在 5-8 月降价冲量（价格 -12%，量 +35%）
            if did == 'D01' and pid == 'P2' and 5 <= m <= 8:
                ap = bp * 0.88
                aq = bq * 1.35
            # 异常注入：D04 的 P1 在 10-12 月结构切换（量 -20%，P3 量 +25%）
            if did == 'D04' and pid == 'P1' and m >= 10:
                aq = bq * 0.80
            if did == 'D04' and pid == 'P3' and m >= 10:
                aq = bq * 1.25
            add_detail('budget', period, did, pid, pname, 'revenue', bq, bp, dname)
            add_detail('actual', period, did, pid, pname, 'revenue', aq, ap, dname)

            # 变动成本：预算按标准单耗 × 标准单价；实际单耗波动 + 对应材料价格波动
            var_ratio = {'P1': 0.55, 'P2': 0.42, 'P3': 0.30}[pid]
            std_unit_cost = bp * var_ratio
            bc_q, ac_q = bq * 1.0, aq * random.uniform(0.96, 1.05)   # 实际单耗含波动
            ac_u = std_unit_cost * random.uniform(0.96, 1.06)
            if did == 'D01' and pid == 'P2' and 5 <= m <= 8:
                ac_u = std_unit_cost * 1.09   # 冲量期间物料涨价
            add_detail('budget', period, did, 'C_' + pid, pname + '变动成本', 'variable_cost', bc_q, std_unit_cost, dname)
            add_detail('actual', period, did, 'C_' + pid, pname + '变动成本', 'variable_cost', ac_q, ac_u, dname)

    # 固定费用：预算按人头/面积等驱动因子给定，实际含一次性支出
    headcount_b = {'D01': 46, 'D02': 38, 'D03': 30, 'D04': 55}.get(did, 20)
    for fi, (fid, fname) in enumerate(FIXED):
        for m, period in enumerate(PERIODS, start=1):
            if fid == 'F1':      # 人员薪酬：人头 × 人均
                bq, bp = headcount_b, 1.35
                aq, ap = headcount_b + random.choice([0, 0, 1, -1]), 1.35 * random.uniform(0.99, 1.03)
            elif fid == 'F2':    # 市场推广
                bq, bp = 1, {'D01': 28, 'D02': 22, 'D03': 16, 'D04': 46}.get(did, 4)
                aq, ap = 1, bp * random.uniform(0.85, 1.25)
                if did == 'D04' and m in (6, 7):
                    ap = bp * 1.9     # 大促超支
            elif fid == 'F3':    # 房租物业（面积 × 单价）
                bq, bp = 1200, 0.012
                aq, ap = 1200, 0.012
            elif fid == 'F4':    # 差旅招待
                bq, bp = 1, 6.0
                aq, ap = 1, bp * random.uniform(0.7, 1.5)
            elif fid == 'F5':    # IT 与软件
                bq, bp = 1, 5.0
                aq, ap = 1, bp * random.uniform(0.95, 1.05)
            else:                # 其他行政
                bq, bp = 1, 3.2
                aq, ap = 1, bp * random.uniform(0.8, 1.3)
            add_detail('budget', period, did, fid, fname, 'fixed_cost', bq, bp, dname)
            add_detail('actual', period, did, fid, fname, 'fixed_cost', aq, ap, dname)

# 非收入中心：只做费用（供应链/总部的固定费用 + 供应链的变动成本）
for did, dname, ctype in DEPTS:
    if ctype == 'revenue_center':
        continue
    for fi, (fid, fname) in enumerate(FIXED):
        for m, period in enumerate(PERIODS, start=1):
            if fid == 'F1':
                hc = 64 if did == 'D05' else 32
                bq, bp = hc, 1.15
                aq, ap = hc, 1.15 * random.uniform(0.99, 1.04)
            elif fid == 'F2':
                bq, bp = 1, 2.0
                aq, ap = 1, bp * random.uniform(0.8, 1.2)
            elif fid == 'F3':
                bq, bp = 2600 if did == 'D05' else 800, 0.011
                aq, ap = bq, bp * random.uniform(1.0, 1.02)
            elif fid == 'F4':
                bq, bp = 1, 3.0
                aq, ap = 1, bp * random.uniform(0.7, 1.4)
            elif fid == 'F5':
                bq, bp = 1, 4.0
                aq, ap = 1, bp * random.uniform(0.95, 1.10)
            else:
                bq, bp = 1, 2.4
                aq, ap = 1, bp * random.uniform(0.85, 1.2)
            add_detail('budget', period, did, fid, fname, 'fixed_cost', bq, bp, dname)
            add_detail('actual', period, did, fid, fname, 'fixed_cost', aq, ap, dname)

# 科目映射表：源系统明细项 → 会计科目 → 管理口径（BP 口径的核心是这一层）
map_rows = [
    # item_id, 明细项, 会计科目, 科目名称, 报表类别, 管理口径, 部门可控
    ('P1', '标准产品', '6001', '主营业务收入', '收入', '营业收入', 1),
    ('P2', '高毛利产品', '6001', '主营业务收入', '收入', '营业收入', 1),
    ('P3', '服务包', '6051', '其他业务收入', '收入', '营业收入', 1),
    ('C_P1', '标准产品变动成本', '6401', '主营业务成本', '成本', '变动成本', 1),
    ('C_P2', '高毛利产品变动成本', '6401', '主营业务成本', '成本', '变动成本', 1),
    ('C_P3', '服务包变动成本', '6402', '其他业务成本', '成本', '变动成本', 1),
    ('F1', '人员薪酬', '660101', '销售费用-职工薪酬', '费用', '可控固定费用', 1),
    ('F2', '市场推广', '660102', '销售费用-业务宣传费', '费用', '可控固定费用', 1),
    ('F3', '房租物业', '660204', '管理费用-房租物业', '费用', '可控固定费用', 1),
    ('F4', '差旅招待', '660103', '销售费用-差旅费', '费用', '可控固定费用', 1),
    ('F5', 'IT 与软件', '660301', '研发费用-软件服务费', '费用', '可控固定费用', 1),
    ('F6', '其他行政', '660202', '管理费用-办公费', '费用', '可控固定费用', 1),
]
# 不可控项单独列一行，体现"可控/不可控分层"（示例：折旧摊销无明细也须有映射）
map_rows.append(('F9', '折旧摊销', '660205', '管理费用-折旧摊销', '费用', '不可控固定费用', 0))
acct_rows = [dict(item_id=a, item_name=b, account_code=c, account_name=d,
                  fs_category=e, mgmt_group=f, controllable=g) for a, b, c, d, e, f, g in map_rows]

pd.DataFrame(dept_rows).to_csv(os.path.join(OUT, 'data', 'dim_dept.csv'), index=False, encoding='utf-8-sig')
pd.DataFrame(acct_rows).to_csv(os.path.join(OUT, 'data', 'dim_account_map.csv'), index=False, encoding='utf-8-sig')
pd.DataFrame(det_rows).to_csv(os.path.join(OUT, 'data', 'fact_detail.csv'), index=False, encoding='utf-8-sig')
print('rows:', len(det_rows), '| depts:', len(dept_rows), '| accounts:', len(acct_rows))
