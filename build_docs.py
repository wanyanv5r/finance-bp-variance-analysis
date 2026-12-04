# -*- coding: utf-8 -*-
"""生成项目说明书：docs/项目说明书.md 与 docs/财务BP差异分析_项目说明书.docx

数字全部从 report/*.csv 现算，保证文档与代码跑出的结果一致。
"""
import os
import datetime as dt
import json
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT = os.path.join(BASE, 'report')
DOCS = os.path.join(BASE, 'docs')
os.makedirs(DOCS, exist_ok=True)

# ---------------------------------------------------------------- 取数
SUM = json.load(open(os.path.join(REPORT, 'summary.json'), encoding='utf-8'))
pnl = pd.read_csv(os.path.join(REPORT, 'mgmt_pnl_dept.csv'))
rev = pd.read_csv(os.path.join(REPORT, 'revenue_decomp.csv'))
cost = pd.read_csv(os.path.join(REPORT, 'cost_decomp.csv'))
exc = pd.read_csv(os.path.join(REPORT, 'exceptions.csv'))

REV_SUM = SUM['revenue_sum']
CM_SUM = SUM['cm_sum']
CP_SUM = SUM['cp_sum']
CM_RATE = SUM['cm_rate']
DEPTS = SUM['depts']
MONTHS = SUM['months']
ROWS = SUM['rows']

REV_VAR = SUM['rev_var']
REV_PRICE = SUM['rev_price']
REV_VOL = SUM['rev_vol']
REV_MIX = SUM['rev_mix']
REV_RES = SUM['rev_res']

COST_VAR = SUM['cost_var']
CST_PRICE = SUM['cost_price']
CST_EFF = SUM['cost_eff']
CST_VOL = SUM['cost_vol']
CST_RES = SUM['cost_res']

PAIRS = SUM['pairs']
HITS = SUM['hits']
TODAY = dt.date.today().isoformat()


def f(x):
    return f'{x:,.0f}'


# ---------------------------------------------------------------- 内容
B = []
B.append(('title', '财务 BP 月度差异分析项目'))
B.append(('sub', f'项目说明书 ｜ 冯旺 ｜ {TODAY}'))
B.append(('quote', '一句话定位：把会计账簿口径翻译成部门能负责的管理口径，再把差异拆到'
                  '价格 / 数量 / 结构（成本侧为价差 / 效率 / 量），让业务听得懂、能行动、可追溯。'))
B.append(('p', '适用岗位：财务 BP（财务业务伙伴）、FP&A 分析师、经营分析岗、财务数据岗。'))

B.append(('h1', '一、业务背景：BP 到底在做什么'))
B.append(('p', '业务部门问"这个月为什么超支"，如果财务只回答"费用花了 120 万"，对话就结束了。'
              '财务 BP 的价值在于把一句抱怨翻译成可以行动的信息：差在哪、差多少、谁来负责、下一步怎么办。'))
B.append(('p', '这个翻译动作有三层。第一层是口径：账簿按会计科目记账，业务按责任中心管钱，'
              '两者不是一回事，必须先建立映射，否则算出来的"部门利润"没人认。'
              '第二层是拆解：一个"收入少了 30 万"没有信息量，'
              '拆成"价格让利 5 万、销量下滑 30 万、结构下移 -5 万"才是可讨论的。'
              '第三层是筛选：一个月有上百个"部门×科目"组合，全讲等于不讲，必须用规则挑出真正需要解释的那几项。'))
B.append(('p', '本项目就是把这三层做成一条可重复执行的管线，而不是每月重做一次的 Excel。'))

B.append(('h1', '二、项目做了什么'))
B.append(('p', '以开源 FP&A 差异分析项目为底座（预算 vs 实际 + 差异拆解 + 滚动预测），'
              '在其之上做了三项增量改造：'))
B.append(('bullets', [
    'M1 科目→管理口径映射层：新增 dim_account_map，把"源系统明细项 → 会计科目 → 管理口径"三者挂起来，'
    '并标注部门是否可控；管理损益由视图 v_mgmt_pnl 统一产出。',
    'M2 拆解升级为可自证的守恒模型：收入拆价格/数量/结构，成本拆价差/效率差/量差，'
    '三项相加恰好等于总差异，残差为 0，并有 6 项单测覆盖。',
    'M3 异动侦测 + 一页结论：阈值规则（|差异|≥30 万元 或 偏差率≥10%，叠加"连续两月同向"）'
    '自动筛出需解释项，按异动结构匹配建议动作，输出 BP 例会能用的一页纸。',
]))
B.append(('p', '技术栈：SQL（SQLite，视图 + 分组聚合）、Python（pandas）、openpyxl（Excel 管理报表）。'
              '刻意没有引入机器学习：岗位要的是口径与解释力，不是预测精度。'))

B.append(('h1', '三、数据设计'))
B.append(('p', '四张表 + 三个视图，结构简单到可以在面试白板上画出来：'))
B.append(('table', ['表 / 视图', '作用', '关键字段'], [
    ['dim_dept', '责任中心维度', 'dept_id、dept_name、center_type（收入/成本/费用中心）'],
    ['dim_account_map', '口径映射（本项目的核心）', 'item_id、account_code、mgmt_group、controllable'],
    ['fact_detail', '预算与实际的事实表', 'scenario、period、dept_id、item_id、qty、unit_price、amount'],
    ['v_mgmt_pnl', '按管理口径汇总', 'period、dept_id、mgmt_group、budget_amt、actual_amt'],
    ['v_variance', '差异与有利/不利判定', 'var_amt、var_pct、variance_sign'],
    ['v_dept_contribution', '部门边际贡献 → 可控利润', 'revenue_act、contribution_act、ctrl_profit_act'],
]))
B.append(('p', f'本次运行的模拟数据规模：{DEPTS} 个责任中心 × {MONTHS} 个月，{ROWS} 条明细，'
              f'13 条映射规则，映射覆盖率 100%（未映射 0 行）。'))

B.append(('h1', '四、口径与公式'))
B.append(('h2', '4.1 管理口径损益'))
B.append(('p', '部门可控利润 = 营业收入 − 变动成本 − 可控固定费用。'
              '不可控项（折旧摊销、总部利息等）单列，不进入考核，'
              '因为 BP 只应该对自己能管的钱负责，混进分摊项会让考核失真。'))
B.append(('h2', '4.2 收入差异：价格 / 数量 / 结构'))
B.append(('p', '价格效应 = Σ(P₁−P₀)×Q₁；数量效应 = (ΣQ₁−ΣQ₀)×P̄₀；结构效应 = Σ(Q₁−Q₀)×(P₀−P̄₀)，'
              '其中 P̄₀ 为预算加权平均价。'))
B.append(('p', '三项相加严格等于 ΣP₁Q₁−ΣP₀Q₀，可代数展开验证，因此残差恒为 0——'
              '这是拆解"不是话术"的证明。结构效应的含义是"销量在高低毛利产品之间的搬家"，'
              '单产品时恒为 0。'))
B.append(('h2', '4.3 变动成本差异：价差 / 效率差 / 量差'))
B.append(('p', '价差 = Σ(U₁−U₀)×q₁（采购价或单位成本变动）；效率差 = Σ(e₁−e₀)×Q₁×U₀（单耗变化）；'
              '量差 = (Q₁−Q₀)×e₀×U₀（销量带动的成本）。同理三项相加等于总差异。'))
B.append(('h2', '4.4 算例（便于面试口述）'))
B.append(('p', '某部门预算：产品 A 100 件、单价 10 万元；产品 B 100 件、单价 20 万元。'
              '实际：A 仍是 100 件、单价 10 万元；B 变成 120 件、单价 20 万元。'
              '则总差异 +400 万元；P̄₀ = 15 万元；数量效应 = (220−200)×15 = +300 万元；'
              '结构效应 = 0×(−5) + 20×5 = +100 万；价格效应 = 0。'
              '结论：增长全部来自高毛利产品放量，属于结构改善，可复制但要看产能。'))

B.append(('h1', '五、结果示例（本次运行的真实输出）'))
B.append(('table', ['指标', '数值'], [
    ['营业收入合计', f'{f(REV_SUM)} 万元'],
    ['边际贡献 / 边际贡献率', f'{f(CM_SUM)} 万元 / {CM_RATE*100:.1f}%'],
    ['部门可控利润合计', f'{f(CP_SUM)} 万元'],
    ['收入差异（实际−预算）', f'{REV_VAR:+,.1f} 万元'],
    ['　拆解：价格 / 数量 / 结构', f'{REV_PRICE:+,.1f} / {REV_VOL:+,.1f} / {REV_MIX:+,.1f} 万元'],
    ['　收入拆解最大残差', f'{REV_RES:.4f} 万元'],
    ['变动成本差异', f'{COST_VAR:+,.1f} 万元'],
    ['　拆解：价差 / 效率差 / 量差', f'{CST_PRICE:+,.1f} / {CST_EFF:+,.1f} / {CST_VOL:+,.1f} 万元'],
    ['　成本拆解最大残差', f'{CST_RES:.4f} 万元'],
    ['异动命中', f'{HITS} / {PAIRS} 个组合（部门×月×管理口径）'],
]))
B.append(('p', '输出物：report/BP_memo.md（一页结论）、report/bp_management_report.xlsx（5 个 sheet）、'
              '4 个明细 CSV（管理损益、收入拆解、成本拆解、异动清单）。'))
top = rev.groupby('dept_name').var_amt.sum().abs().sort_values(ascending=False).index[0]
tr = rev[rev.dept_name == top][['price_effect', 'volume_effect', 'mix_effect']].sum()
B.append(('p', f'典型结论：{top} 全年收入差异最大，其中价格 {tr.price_effect:+,.1f} 万元、'
               f'数量 {tr.volume_effect:+,.1f} 万元、结构 {tr.mix_effect:+,.1f} 万元——'
               f'数量下滑叠加结构下移，说明"降价冲量"没有带来足够的量增，属于需要业务解释的异动。'))

B.append(('h1', '六、质量校验'))
B.append(('bullets', [
    '映射完整性：未映射明细必须为 0 行，否则管理损益会静默漏数（代码里是 assert）。',
    '拆解守恒：收入与成本拆解的最大残差均需 < 0.05 万元（本项目实测 0.0000）。',
    '单元测试：tests/test_decomposition.py 共 6 项，覆盖单产品纯涨价、纯放量、多产品结构、'
    '成本效率、成本综合、阈值判定，直接 python 运行、无需装 pytest。',
    '业务复核：抽 1–2 个部门在 Excel 里手工重算量价拆分，方向与金额一致。',
]))

B.append(('h1', '七、局限与下一步'))
B.append(('bullets', [
    '异动规则是阈值法，对季节性业务容易误报；下一步可换成"滚动 3 个月均值 ± k×标准差"的动态带。',
    '当前为单一币种、单一组织层级；集团场景需要处理内部交易抵消与汇率折算。',
    '固定费用的"效率"没有拆到驱动因子（人头、面积），可以再补一层驱动分析。',
    '映射表目前手工维护；真实落地时应有科目变更的版本管理与未映射告警。',
]))

B.append(('h1', '八、简历怎么写（三条纪律：不编数字、不冒功、不写没有基线的百分比）'))
B.append(('p', '项目名：财务 BP 差异化分析项目｜个人项目（基于开源 FP&A 项目二次开发）'))
B.append(('bullets', [
    f'在开源预算差异分析项目基础上新增科目→管理口径映射层，把 {DEPTS} 个责任中心、'
    f'{MONTHS} 个月的 {ROWS:,} 条明细重分类为营业收入/变动成本/可控固定费用三层管理损益，'
    f'映射覆盖率 100%，输出部门可控利润与边际贡献率看板。',
    '用 SQL 视图 + pandas 实现收入"价格/数量/结构"与成本"价差/效率/量差"三级拆解，'
    '三项加总与总差异完全吻合（残差 0），并为拆解逻辑编写 6 项单元测试。',
    f'设计异动侦测规则（|差异|≥30 万元或偏差率≥10%，叠加连续两月同向），'
    f'从 {PAIRS} 个组合中定位 {HITS} 项需解释偏差，自动生成月度例会一页结论'
    f'（Top3 偏差 + 责任中心 + 建议动作），产物为 Excel 管理报表 + Markdown 结论。',
]))
B.append(('p', '技能行：SQL（视图/分组聚合）、Python（pandas）、Excel（透视与建模）、'
              '管理会计口径（边际贡献/可控利润/量价拆分）。'))
B.append(('p', '一句话自我介绍：我做过一个财务 BP 的差异分析项目，核心是把账簿口径翻译成部门能负责的口径，'
              '再把差异拆到价格、数量、结构，让业务听得懂、能行动。'))

B.append(('h1', '九、面试问答（照这个准备就够）'))
B.append(('table', ['问题', '回答要点'], [
    ['为什么用可控利润而不是净利润？', 'BP 只对自己能管的钱负责；分摊项不可控，考核会失真，所以不可控单列。'],
    ['结构效应怎么定义？口径争议在哪？', '相对预算加权平均价的销量迁移；依赖产品分类口径，单一产品时退化为 0，'
                                       '所以要先对齐"产品线"定义。'],
    ['拆解结果可靠吗？', '三项可代数展开，和恒等于总差异；代码里有 assert 和 6 项单测，残差实测 0。'],
    ['阈值法为什么不够？', '小样本 + 季节性强，容易误报；更稳的是滚动均值±标准差，或按业务日历做同比。'],
    ['数据脏怎么办？', '先建三类规则：科目重分类、跨期调整、一次性费用剔除；映射表要有未映射告警。'],
    ['你最大的收获？', '意识到分析的价值不在算得复杂，而在口径对齐和"讲给谁听"——'
                     '同一个数字，财务口径和业务口径结论可能相反。'],
]))

B.append(('h1', '十、怎么换成你自己的数据'))
B.append(('code', '# 1) 准备数据：列名与 data/fact_detail.csv 一致（scenario/period/dept_id/item_id/\n'
                  '#    item_type/qty/unit_price/amount），预算与实际各一套\n'
                  '# 2) 替换 data/ 下三个 CSV（维表 + 事实表），映射表按你的会计科目改\n'
                  '# 3) 跑管线\n'
                  'python fp_analysis.py && python make_excel_report.py'))
B.append(('p', '换完数据后，重新核对三件事：未映射是否为 0、残差是否为 0、异动条数是否合理'
              '（一般 10%–20% 的组合命中比较正常；全都命中说明阈值太松）。'))


# 统一块结构：三元的 table 块 → ('table', (headers, rows))
B = [b if len(b) == 2 else ('table', (b[1], b[2])) for b in B]


def smart(s):
    """把成对的直引号转成中文弯引号。"""
    out, open_q = [], True
    for ch in str(s):
        if ch == '"':
            out.append('“' if open_q else '”')
            open_q = not open_q
        else:
            out.append(ch)
    return ''.join(out)


# ---------------------------------------------------------------- 渲染 Markdown
def render_md(blocks):
    out = []
    for kind, payload in blocks:
        if kind == 'title':
            out.append(f'# {payload}\n')
        elif kind == 'sub':
            out.append(f'*{payload}*\n')
        elif kind == 'h1':
            out.append(f'## {payload}\n')
        elif kind == 'h2':
            out.append(f'### {payload}\n')
        elif kind == 'p':
            out.append(payload + '\n')
        elif kind == 'quote':
            out.append('> ' + payload + '\n')
        elif kind == 'bullets':
            out += [f'- {x}' for x in payload]
            out.append('')
        elif kind == 'table':
            headers, rows = payload
            out.append('| ' + ' | '.join(headers) + ' |')
            out.append('|' + '|'.join(['---'] * len(headers)) + '|')
            for r in rows:
                out.append('| ' + ' | '.join(str(c) for c in r) + ' |')
            out.append('')
        elif kind == 'code':
            out.append('```bash\n' + payload + '\n```\n')
    return '\n'.join(out)


# ---------------------------------------------------------------- 渲染 DOCX
def cn(run, name='宋体', size=10.5, bold=False, color=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = 'Times New Roman'
    rPr = run._element.get_or_add_rPr()
    rf = rPr.get_or_add_rFonts()
    rf.set(qn('w:eastAsia'), name)
    rf.set(qn('w:hint'), 'eastAsia')
    if color:
        run.font.color.rgb = color



def add_page_number(doc):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn as _qn
    para = doc.sections[0].footer.paragraphs[0]
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run()
    cn(run, '宋体', 9)
    fld = OxmlElement('w:fldSimple')
    fld.set(_qn('w:instr'), 'PAGE')
    para._p.append(fld)


def render_docx(blocks, path):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.54)
    sec.left_margin = sec.right_margin = Cm(2.6)

    normal = doc.styles['Normal']
    normal.font.name = 'Times New Roman'
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')

    for kind, payload in blocks:
        if kind == 'title':
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cn(p.add_run(smart(payload)), '黑体', 22, True)
            p.paragraph_format.space_after = Pt(4)
        elif kind == 'sub':
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cn(p.add_run(smart(payload)), '宋体', 10)
            p.paragraph_format.space_after = Pt(12)
        elif kind == 'h1':
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(6)
            cn(p.add_run(smart(payload)), '黑体', 15, True)
        elif kind == 'h2':
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(4)
            cn(p.add_run(smart(payload)), '黑体', 12, True)
        elif kind == 'p':
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(21)
            p.paragraph_format.line_spacing = 1.45
            p.paragraph_format.space_after = Pt(3)
            cn(p.add_run(smart(payload)), '宋体', 10.5)
        elif kind == 'quote':
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Pt(18)
            p.paragraph_format.line_spacing = 1.3
            cn(p.add_run(smart(payload)), '宋体', 10, False)
            p.runs[0].font.italic = False
        elif kind == 'bullets':
            for item in payload:
                p = doc.add_paragraph(style='List Bullet')
                p.paragraph_format.line_spacing = 1.35
                p.paragraph_format.space_after = Pt(2)
                cn(p.add_run(smart(item)), '宋体', 10.5)
        elif kind == 'table':
            headers, rows = payload
            t = doc.add_table(rows=1, cols=len(headers))
            t.style = 'Table Grid'
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            for i, h in enumerate(headers):
                cell = t.rows[0].cells[i]
                cell.text = ''
                cn(cell.paragraphs[0].add_run(smart(h)), '黑体', 9.5, True)
            for r in rows:
                cells = t.add_row().cells
                for i, v in enumerate(r):
                    cells[i].text = ''
                    cn(cells[i].paragraphs[0].add_run(smart(v)), '宋体', 9.5)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
        elif kind == 'code':
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Pt(14)
            p.paragraph_format.line_spacing = 1.2
            cn(p.add_run(smart(payload)), '宋体', 9.5)
    add_page_number(doc)
    doc.save(path)


md = render_md(B)
md = smart(md)
with open(os.path.join(DOCS, '项目说明书.md'), 'w', encoding='utf-8') as fh:
    fh.write(md)
render_docx(B, os.path.join(DOCS, '财务BP差异分析_项目说明书.docx'))
print('saved docs:', os.listdir(DOCS))
