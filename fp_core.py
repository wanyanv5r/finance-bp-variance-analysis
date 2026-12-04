# -*- coding: utf-8 -*-
"""差异拆解核心算法（纯函数，不碰数据库，方便单测）。

坐标约定：
  q0 / q1 : 预算 / 实际 数量（收入侧=销量；成本侧=成本数量）
  amt0/ amt1: 预算 / 实际 金额
守恒性（本项目最重要的自证）：
  收入：价格 + 数量 + 结构 == 总差异
  成本：价差 + 效率 + 量差 == 总差异
"""
from typing import Iterable, Mapping, Dict


def _as_list(items: Iterable[Mapping]) -> list:
    return [dict(x) for x in items]


def decompose_revenue(items: Iterable[Mapping]) -> Dict[str, float]:
    """收入差异拆成 价格 / 数量 / 结构。

    price  = Σ (P1i - P0i) * Q1i            P = amt / q
    volume = (ΣQ1 - ΣQ0) * P0bar            P0bar = Σ amt0 / Σ q0（加权平均预算价）
    mix    = Σ (Q1i - Q0i) * (P0i - P0bar)  「结构」= 相对平均价的偏移
    """
    rows = _as_list(items)
    q0s = sum(r['q0'] for r in rows)
    amt0s = sum(r['amt0'] for r in rows)
    amt1s = sum(r['amt1'] for r in rows)
    if q0s == 0:
        raise ValueError('预算数量合计为 0，无法计算加权平均价')
    p0bar = amt0s / q0s

    price = volume = mix = 0.0
    for r in rows:
        p0 = r['amt0'] / r['q0'] if r['q0'] else 0.0
        p1 = r['amt1'] / r['q1'] if r['q1'] else 0.0
        price += (p1 - p0) * r['q1']
        mix += (r['q1'] - r['q0']) * (p0 - p0bar)
    volume = (sum(r['q1'] for r in rows) - q0s) * p0bar

    var = amt1s - amt0s
    return dict(var_amt=round(var, 2), price_effect=round(price, 2),
                volume_effect=round(volume, 2), mix_effect=round(mix, 2),
                residual=round(var - price - volume - mix, 4))


def decompose_cost(items: Iterable[Mapping], sales_qty0: float,
                   sales_qty1: float) -> Dict[str, float]:
    """变动成本差异拆成 价差 / 效率差（单耗）/ 量差。

    U = amt / q（单位成本），e = q / 销售收入量（单耗）
    price      = Σ (U1 - U0) * q1
    efficiency = Σ (e1 - e0) * Q1 * U0
    volume     = (Q1 - Q0) * e0 * U0
    """
    rows = _as_list(items)
    if not sales_qty0 or not sales_qty1:
        raise ValueError('销售收入量为 0，无法计算单耗')
    amt0s = sum(r['amt0'] for r in rows)
    amt1s = sum(r['amt1'] for r in rows)

    price = eff = vol = 0.0
    for r in rows:
        u0 = r['amt0'] / r['q0'] if r['q0'] else 0.0
        u1 = r['amt1'] / r['q1'] if r['q1'] else 0.0
        e0 = r['q0'] / sales_qty0
        e1 = r['q1'] / sales_qty1
        price += (u1 - u0) * r['q1']
        eff += (e1 - e0) * sales_qty1 * u0
        vol += e0 * u0
    vol = vol * (sales_qty1 - sales_qty0)

    var = amt1s - amt0s
    return dict(var_amt=round(var, 2), price_effect=round(price, 2),
                efficiency_effect=round(eff, 2), volume_effect=round(vol, 2),
                residual=round(var - price - eff - vol, 4))


def is_anomaly(var_amt: float, var_pct: float, threshold_amt: float = 30.0,
               threshold_pct: float = 10.0) -> bool:
    """异动判定：绝对额或偏差率任一超阈值。"""
    if var_pct is None:
        return abs(var_amt) >= threshold_amt
    return abs(var_amt) >= threshold_amt or abs(var_pct) >= threshold_pct


def sign_label(mgmt_group: str, actual: float, budget: float) -> str:
    """有利/不利：收入超预算为有利，成本费用超预算为不利。"""
    if mgmt_group == '营业收入':
        return 'favorable' if actual >= budget else 'unfavorable'
    return 'favorable' if actual <= budget else 'unfavorable'
