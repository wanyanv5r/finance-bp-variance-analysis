# -*- coding: utf-8 -*-
"""拆解守恒性测试（无需 pytest，直接 python tests/test_decomposition.py）。

验证三件事：
1) 收入拆解三项之和 == 总差异（残差 0）
2) 成本拆解三项之和 == 总差异（残差 0）
3) 单产品时结构效应 == 0；纯涨价、纯放量等极端场景方向正确
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fp_core import decompose_revenue, decompose_cost, is_anomaly  # noqa: E402

EPS = 0.01


def near(a, b, eps=EPS):
    return abs(a - b) < eps


def t_single_product_price_only():
    """只有价格变化：全部落在价格效应。"""
    r = decompose_revenue([dict(q0=100, amt0=1000.0, q1=100, amt1=1100.0)])
    assert near(r['price_effect'], 100), r
    assert near(r['volume_effect'], 0), r
    assert near(r['mix_effect'], 0), r


def t_single_product_volume_only():
    """只有数量变化：全部落在数量效应，结构为 0。"""
    r = decompose_revenue([dict(q0=100, amt0=1000.0, q1=120, amt1=1200.0)])
    assert near(r['price_effect'], 0), r
    assert near(r['volume_effect'], 200), r
    assert near(r['mix_effect'], 0), r


def t_multi_product_mix():
    """量向高价品倾斜：结构效应为正且三项守恒。"""
    items = [dict(q0=100, amt0=1000.0, q1=100, amt1=1000.0),    # P0=10
             dict(q0=100, amt0=2000.0, q1=120, amt1=2400.0)]    # P0=20
    r = decompose_revenue(items)
    assert near(r['mix_effect'] + r['volume_effect'] + r['price_effect'], r['var_amt']), r
    assert near(r['residual'], 0), r
    assert r['mix_effect'] > 0, r


def t_cost_efficiency():
    """单耗上升 5%：效率差为成本增加的主要来源。"""
    r = decompose_cost([dict(q0=100, amt0=500.0, q1=105, amt1=525.0)],
                       sales_qty0=100, sales_qty1=100)
    assert near(r['efficiency_effect'], 25), r
    assert near(r['residual'], 0), r


def t_cost_all_components():
    """量、价、单耗同时变化仍守恒。"""
    r = decompose_cost([dict(q0=100, amt0=500.0, q1=130, amt1=715.0)],
                       sales_qty0=100, sales_qty1=120)
    assert near(r['price_effect'] + r['efficiency_effect'] + r['volume_effect'], r['var_amt']), r
    assert near(r['residual'], 0), r


def t_threshold():
    assert is_anomaly(35, 3) is True          # 金额超阈值
    assert is_anomaly(10, 12) is True         # 偏差率超阈值
    assert is_anomaly(10, 3) is False         # 都不超
    assert is_anomaly(10, None) is False      # 预算为 0 时只看金额


if __name__ == '__main__':
    fns = [v for k, v in sorted(globals().items()) if k.startswith('t_')]
    for fn in fns:
        fn()
        print('PASS', fn.__name__)
    print('\n全部 %d 项测试通过' % len(fns))
