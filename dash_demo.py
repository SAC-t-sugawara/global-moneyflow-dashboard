#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""デモ用ダミー系列（ネットワーク不要）。"""
from __future__ import annotations

import math
import random
from datetime import datetime

import pandas as pd

import dash_config as cfg


def demo_data() -> dict[str, pd.Series]:
    """直接のnumpy依存なしで、再現可能なダミー系列を生成する。"""
    rng = random.Random(42)

    end = pd.Timestamp(datetime.now(cfg.JST).date())
    start = cfg.start_ts()

    business_days = pd.bdate_range(start=start, end=end)
    calendar_days = pd.date_range(start=start, end=end, freq="D")
    weekly = pd.date_range(start=start, end=end, freq="W-WED")
    quarterly = pd.date_range(start=start, end=end, freq="QE-DEC")

    def walk(index, initial, drift, volatility):
        price = float(initial)
        values = []

        for _ in index:
            price *= math.exp(rng.gauss(drift, volatility))
            values.append(price)

        return pd.Series(values, index=index, dtype=float)

    def reverted(index, level, volatility, lower, upper):
        value = level
        values = []

        for _ in index:
            value += (level - value) * 0.04 + rng.gauss(0.0, volatility)
            value = min(max(value, lower), upper)
            values.append(value)

        return pd.Series(values, index=index, dtype=float)

    data = {
        cfg.BTC: walk(calendar_days, 60000, 0.0007, 0.026),
        cfg.SPX: walk(business_days, 5800, 0.0004, 0.009),
        cfg.N225: walk(business_days, 39000, 0.0004, 0.012),
        cfg.SX5E: walk(business_days, 4900, 0.0003, 0.010),
        cfg.GOLD: walk(business_days, 2600, 0.0005, 0.008),
        cfg.DXY: walk(business_days, 104, 0.0, 0.003),
        cfg.VIX: reverted(business_days, 18, 0.7, 11, 45),
        cfg.M2: walk(weekly, 21000, 0.0010, 0.001),
        cfg.MMF: walk(quarterly, 6800, 0.008, 0.020),
        cfg.HY: reverted(business_days, 3.4, 0.06, 2.2, 6.5),
        cfg.BOND_VOL: reverted(business_days, 8, 0.3, 3, 18),
        cfg.STABLE: walk(calendar_days, 160, 0.0006, 0.004),
    }

    for label, initial, drift, volatility in [
        ("英国 (FTSE 100)", 7800, 0.0003, 0.008),
        ("ドイツ (DAX)", 18500, 0.0004, 0.009),
        ("中国 (上海総合)", 3100, 0.0002, 0.011),
        ("香港 (ハンセン)", 17500, 0.0001, 0.014),
        ("インド (Nifty 50)", 23500, 0.0006, 0.009),
        ("ブラジル (BOVESPA)", 125000, 0.0003, 0.013),
        ("オーストラリア (ASX)", 8200, 0.0003, 0.008),
        ("カナダ (TSX)", 24500, 0.0003, 0.008),
        (cfg.TLT, 95, -0.0002, 0.007),
        (cfg.IEF, 102, -0.0001, 0.005),
        (cfg.HYG, 78, 0.0002, 0.006),
        (cfg.LQD, 112, 0.0001, 0.005),
        (cfg.VNQ, 85, 0.0002, 0.010),
        (cfg.EEM, 42, 0.0003, 0.012),
        (cfg.EFA, 78, 0.0003, 0.009),
        (cfg.WTI, 72, 0.0002, 0.018),
    ]:
        data[label] = walk(business_days, initial, drift, volatility)

    return data
