# -*- coding: utf-8 -*-
"""把 report/*.csv 渲染成管理层可直接打开的 Excel（openpyxl）。

产出：report/BP差异分析_管理报表.xlsx
  Sheet1 说明 / Sheet2 管理损益 / Sheet3 收入拆解 / Sheet4 成本拆解 / Sheet5 异动清单
"""
import os
import datetime as dt
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(BASE, 'report')
OUT = os.path.join(REPORT, 'bp_management_report.xlsx')

HEAD_FILL = PatternFill('solid', fgColor='1F3864')
HEAD_FONT = Font(color='FFFFFF', bold=True, size=10, name='微软雅黑')
BODY_FONT = Font(size=10, name='微软雅黑')
BAD_FONT = Font(size=10, name='微软雅黑', color='C00000')
GOOD_FONT = Font(size=10, name='微软雅黑', color='1E7145')
THIN = Side(style='thin', color='D9D9D9')
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
NUM = '#,##0.0'
PCT = '0.0%'


def write_sheet(ws, df, title, num_cols=(), pct_cols=(), sign_col=None):
    ws.sheet_view.showGridLines = False
    ws['A1'] = title
    ws['A1'].font = Font(size=13, bold=True, name='微软雅黑', color='1F3864')
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(len(df.columns), 2))

    for j, col in enumerate(df.columns, start=1):
        c = ws.cell(row=3, column=j, value=col)
        c.fill, c.font, c.border = HEAD_FILL, HEAD_FONT, BORDER
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

    for i, row in enumerate(df.itertuples(index=False), start=4):
        for j, val in enumerate(row, start=1):
            c = ws.cell(row=i, column=j, value=val)
            c.font, c.border = BODY_FONT, BORDER
            name = df.columns[j - 1]
            if name in num_cols:
                c.number_format = NUM
                c.alignment = Alignment(horizontal='right')
            elif name in pct_cols:
                c.number_format = PCT
                c.alignment = Alignment(horizontal='right')
            if sign_col and name == sign_col:
                c.font = BAD_FONT if val == 'unfavorable' else GOOD_FONT
    # 列宽
    for j, col in enumerate(df.columns, start=1):
        width = max(12, min(26, int(max([len(str(col))] + [len(str(v)) for v in df[col]]) * 1.6)))
        ws.column_dimensions[get_column_letter(j)].width = width
    ws.freeze_panes = 'A4'
    ws.auto_filter.ref = f'A3:{get_column_letter(len(df.columns))}{3 + len(df)}'


def main():
    pnl = pd.read_csv(os.path.join(REPORT, 'mgmt_pnl_dept.csv'))
    rev = pd.read_csv(os.path.join(REPORT, 'revenue_decomp.csv'))
    cost = pd.read_csv(os.path.join(REPORT, 'cost_decomp.csv'))
    exc = pd.read_csv(os.path.join(REPORT, 'exceptions.csv'))

    wb = Workbook()

    # ---------------- Sheet1 说明
    ws = wb.active
    ws.title = '说明'
    ws.sheet_view.showGridLines = False
    lines = [
        ('财务 BP 月度差异分析 · 管理报表', 14, True, '1F3864'),
        ('', 10, False, '000000'),
        (f'生成时间：{dt.datetime.now():%Y-%m-%d %H:%M}', 10, False, '595959'),
        ('数据来源：data/fact_detail.csv（当前为 gen_data.py 生成的模拟数据，替换后重跑即可）', 10, False, '595959'),
        ('', 10, False, '000000'),
        ('口径定义', 11, True, '1F3864'),
        ('营业收入：会计科目 6001/6051 归集；变动成本：6401/6402；可控固定费用：部门可负责的期间费用', 10, False, '000000'),
        ('部门可控利润 = 营业收入 − 变动成本 − 可控固定费用（不可控项单列，不参与考核）', 10, False, '000000'),
        ('差异 = 实际 − 预算；收入超预算为「有利」，成本费用超预算为「不利」', 10, False, '000000'),
        ('', 10, False, '000000'),
        ('拆解公式（三项相加恰好等于总差异，残差应为 0）', 11, True, '1F3864'),
        ('收入：价格 = Σ(P₁−P₀)×Q₁；数量 = (ΣQ₁−ΣQ₀)×P̄₀；结构 = Σ(Q₁−Q₀)×(P₀−P̄₀)', 10, False, '000000'),
        ('成本：价差 = Σ(U₁−U₀)×q₁；效率差 = Σ(e₁−e₀)×Q₁×U₀；量差 = (Q₁−Q₀)×e₀×U₀（e=单耗）', 10, False, '000000'),
        ('', 10, False, '000000'),
        ('异动规则', 11, True, '1F3864'),
        ('|差异| ≥ 30 万元 或 |偏差率| ≥ 10%，命中即进入「异动清单」；同时标注是否连续两月同向', 10, False, '000000'),
    ]
    for i, (text, size, bold, color) in enumerate(lines, start=1):
        c = ws.cell(row=i, column=1, value=text)
        c.font = Font(size=size, bold=bold, name='微软雅黑', color=color)
    ws.column_dimensions['A'].width = 110

    # ---------------- Sheet2 管理损益
    p = pnl[['period', 'dept_name', 'revenue_act', 'var_cost_act', 'contribution_act',
             'ctrl_fixed_act', 'ctrl_profit_act']].copy()
    p.columns = ['期间', '责任中心', '营业收入', '变动成本', '边际贡献', '可控固定费用', '可控利润']
    p['边际贡献率'] = (p['边际贡献'] / p['营业收入']).round(4)
    write_sheet(wb.create_sheet('管理损益'), p, '管理口径损益（部门×月，万元）',
                num_cols=['营业收入', '变动成本', '边际贡献', '可控固定费用', '可控利润'],
                pct_cols=['边际贡献率'])

    # ---------------- Sheet3 收入拆解
    r = rev.copy()
    r['差异率'] = (r['var_amt'] / r['revenue_budget']).round(4)
    r['性质'] = r['var_amt'].apply(lambda x: 'favorable' if x >= 0 else 'unfavorable')
    r = r[['period', 'dept_name', 'revenue_budget', 'revenue_actual', 'var_amt', '差异率',
           'price_effect', 'volume_effect', 'mix_effect', 'residual', '性质']]
    r.columns = ['期间', '责任中心', '收入预算', '收入实际', '收入差异', '差异率',
                 '价格效应', '数量效应', '结构效应', '残差', '性质']
    write_sheet(wb.create_sheet('收入拆解'), r, '收入差异：价格 / 数量 / 结构（万元）',
                num_cols=['收入预算', '收入实际', '收入差异', '价格效应', '数量效应', '结构效应', '残差'],
                pct_cols=['差异率'], sign_col='性质')

    # ---------------- Sheet4 成本拆解
    c = cost.copy()
    c['差异率'] = (c['var_amt'] / c['cost_budget']).round(4)
    # 成本：差异为正=超支=不利
    c['性质'] = c['var_amt'].apply(lambda x: 'favorable' if x <= 0 else 'unfavorable')
    c = c[['period', 'dept_id', 'cost_budget', 'cost_actual', 'var_amt', '差异率',
           'price_effect', 'efficiency_effect', 'volume_effect', 'residual', '性质']]
    c.columns = ['期间', '责任中心', '成本预算', '成本实际', '成本差异', '差异率',
                 '价差', '效率差', '量差', '残差', '性质']
    write_sheet(wb.create_sheet('成本拆解'), c, '变动成本差异：价差 / 效率差 / 量差（万元）',
                num_cols=['成本预算', '成本实际', '成本差异', '价差', '效率差', '量差', '残差'],
                pct_cols=['差异率'], sign_col='性质')

    # ---------------- Sheet5 异动清单
    e = exc.copy()
    e['性质'] = e['variance_sign'].map({'favorable': '有利', 'unfavorable': '不利'})
    e['连续两月同向'] = e['two_month'].map({1: '是', 0: '否'})
    e = e[['period', 'dept_name', 'mgmt_group', 'budget_amt', 'actual_amt', 'var_amt',
           'var_pct', '性质', '连续两月同向']]
    e.columns = ['期间', '责任中心', '管理口径', '预算', '实际', '差异', '偏差率', '性质', '连续两月同向']
    e['偏差率'] = e['偏差率'] / 100
    write_sheet(wb.create_sheet('异动清单'), e, '需重点关注：|差异|≥30 万元 或 偏差率≥10%',
                num_cols=['预算', '实际', '差异'], pct_cols=['偏差率'])

    wb.save(OUT)
    print('saved', OUT)


if __name__ == '__main__':
    main()
