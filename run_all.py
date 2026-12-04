# -*- coding: utf-8 -*-
"""一键跑完整管线：造数 → 分析 → Excel 报表 → 文档。

用法：python run_all.py
"""
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
STEPS = [
    ('生成模拟数据', 'gen_data.py'),
    ('拆解单元测试', os.path.join('tests', 'test_decomposition.py')),
    ('主流程分析', 'fp_analysis.py'),
    ('Excel 管理报表', 'make_excel_report.py'),
    ('生成项目文档', 'build_docs.py'),
]


def main():
    for title, script in STEPS:
        print('\n=== %s ===' % title)
        ret = subprocess.call([sys.executable, os.path.join(BASE, script)], cwd=BASE)
        if ret != 0:
            print('步骤失败：%s（退出码 %d）' % (script, ret))
            return ret
    print('\n完成。产物在 report/ 与 docs/')
    return 0


if __name__ == '__main__':
    sys.exit(main())
