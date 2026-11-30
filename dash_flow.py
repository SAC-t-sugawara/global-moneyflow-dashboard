#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""マネーフロー概念モデル（資産クラス・地域への配分推定）。

注意:
    実際の資金移動額ではない。複数指数・ETFには重複する投資対象が含まれる。
"""
from __future__ import annotations

import math
from collections import defaultdict

import pandas as pd

import dash_config as cfg
import dash_metrics as mx

FLOW_CLASSES = ["株式", "債券", "商品", "暗号資産", "不動産"]

FLOW_REGIONS = [
    "北米", "欧州", "日本", "アジア", "ラテン",
    "大洋州", "新興国", "先進国", "グローバル",
]

FLOW_CLASS_COLORS = [
    "#38bdf8", "#818cf8", "#fbbf24", "#f472b6", "#34d399",
]

ASSET_CLASS_MAP = {
    cfg.BTC: "暗号資産",
    cfg.SPX: "株式",
    cfg.N225: "株式",
    cfg.SX5E: "株式",
    cfg.GOLD: "商品",
    **{label: "株式" for label in cfg.WORLD_INDEX_TICKERS},
    cfg.TLT: "債券",
    cfg.IEF: "債券",
    cfg.HYG: "債券",
    cfg.LQD: "債券",
    cfg.VNQ: "不動産",
    cfg.EEM: "株式",
    cfg.EFA: "株式",
    cfg.WTI: "商品",
}

ASSET_REGION_MAP = {
    cfg.BTC: "グローバル",
    cfg.SPX: "北米",
    cfg.N225: "日本",
    cfg.SX5E: "欧州",
    cfg.GOLD: "グローバル",
    "英国 (FTSE 100)": "欧州",
    "ドイツ (DAX)": "欧州",
    "中国 (上海総合)": "アジア",
    "香港 (ハンセン)": "アジア",
    "インド (Nifty 50)": "アジア",
    "ブラジル (BOVESPA)": "ラテン",
    "オーストラリア (ASX)": "大洋州",
    "カナダ (TSX)": "北米",
    cfg.TLT: "北米",
    cfg.IEF: "北米",
    cfg.HYG: "北米",
    cfg.LQD: "北米",
    cfg.VNQ: "北米",
    cfg.EEM: "新興国",
    cfg.EFA: "先進国",
    cfg.WTI: "グローバル",
}


def flow_score(s, days: int = 30):
    """価格リターンをtanhで[-1, 1]に変換した参考スコア。"""
    change = mx.period_return(s, days)

    if change is None:
        return None

    return math.tanh(change / 15.0)


def build_sankey_flow(data: dict) -> dict:
    """上昇・下落モメンタム → 資産クラス → 地域 のサンキー用データ"""
    source_nodes = ["上昇モメンタム", "下落モメンタム"]

    class_nodes = [
        f"{direction}：{asset_class}"
        for direction in ("上昇", "下落")
        for asset_class in FLOW_CLASSES
    ]

    nodes = source_nodes + class_nodes + FLOW_REGIONS
    node_index = {name: i for i, name in enumerate(nodes)}

    node_colors = (
        ["#34d399", "#fb7185"]
        + FLOW_CLASS_COLORS
        + FLOW_CLASS_COLORS
        + ["#64748b"] * len(FLOW_REGIONS)
    )

    asset_scores = {}
    buckets = defaultdict(float)

    for label, asset_class in ASSET_CLASS_MAP.items():
        score = flow_score(data.get(label), 30)

        if score is None:
            continue

        region = ASSET_REGION_MAP[label]
        asset_scores[label] = score

        if abs(score) <= 1e-12:
            continue

        direction = "上昇" if score > 0 else "下落"
        buckets[(direction, asset_class, region)] += abs(score)

    links = []

    for direction in ("上昇", "下落"):
        source_name = f"{direction}モメンタム"
        link_color = (
            "rgba(52,211,153,0.35)" if direction == "上昇"
            else "rgba(251,113,133,0.35)"
        )

        for asset_class in FLOW_CLASSES:
            class_node = f"{direction}：{asset_class}"

            region_strengths = {
                region: buckets[(direction, asset_class, region)]
                for region in FLOW_REGIONS
            }

            total = sum(region_strengths.values())

            if total <= 0:
                continue

            links.append({
                "source": node_index[source_name],
                "target": node_index[class_node],
                "value": total,
                "color": link_color,
            })

            for region, strength in region_strengths.items():
                if strength <= 0:
                    continue

                links.append({
                    "source": node_index[class_node],
                    "target": node_index[region],
                    "value": strength,
                    "color": link_color,
                })

    return {
        "nodes": nodes,
        "node_colors": node_colors,
        "links": links,
        "asset_scores": asset_scores,
    }


def build_flow(data: dict) -> dict:
    """上昇・下落モメンタム → 資産クラス → 地域の概念モデル。"""
    asset_scores: dict[str, float] = {}
    class_values = {name: [] for name in FLOW_CLASSES}
    region_values = {name: [] for name in FLOW_REGIONS}
    buckets = defaultdict(float)

    for label, asset_class in ASSET_CLASS_MAP.items():
        score = flow_score(data.get(label), 30)

        if score is None:
            continue

        region = ASSET_REGION_MAP[label]

        asset_scores[label] = score
        class_values[asset_class].append(score)
        region_values[region].append(score)

        if abs(score) <= 1e-12:
            continue

        direction = "上昇" if score > 0 else "下落"
        buckets[(direction, asset_class, region)] += abs(score)

    class_scores = {
        name: (sum(values) / len(values) if values else None)
        for name, values in class_values.items()
    }
    region_scores = {
        name: (sum(values) / len(values) if values else None)
        for name, values in region_values.items()
    }

    # 地域×資産クラスの平均スコアと平均1ヶ月リターン
    grouped = defaultdict(list)

    for label, score in asset_scores.items():
        grouped[(ASSET_REGION_MAP[label], ASSET_CLASS_MAP[label])].append({
            "score": score,
            "return": mx.period_return(data.get(label), 30),
        })

    matrix = []

    for region in FLOW_REGIONS:
        row = []

        for asset_class in FLOW_CLASSES:
            values = grouped[(region, asset_class)]
            scores = [item["score"] for item in values]
            returns = [item["return"] for item in values if item["return"] is not None]

            row.append({
                "score": (sum(scores) / len(scores) if scores else None),
                "return": (sum(returns) / len(returns) if returns else None),
                "count": len(values),
            })

        matrix.append(row)

    positive = [max(0.0, class_scores.get(name) or 0.0) for name in FLOW_CLASSES]

    sankey = build_sankey_flow(data)

    return {
        "classes": FLOW_CLASSES,
        "regions": FLOW_REGIONS,
        "class_colors": FLOW_CLASS_COLORS,
        "class_scores": class_scores,
        "region_scores": region_scores,
        "asset_scores": asset_scores,
        "matrix": matrix,
        "rotation": {
            "labels": FLOW_CLASSES,
            "values": positive,
            "colors": FLOW_CLASS_COLORS,
        },
        "up_down": {
            "up": sum(v for v in asset_scores.values() if v > 0),
            "down": sum(-v for v in asset_scores.values() if v < 0),
        },
        "sankey": sankey,
    }
