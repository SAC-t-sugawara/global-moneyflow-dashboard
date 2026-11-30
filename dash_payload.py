#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""画面に渡すJSONペイロードを組み立てる。"""
from __future__ import annotations

import math

import pandas as pd

import dash_config as cfg
import dash_metrics as mx


def _spark(s: pd.Series, points: int = 40) -> list:
    if s is None or len(s) < 2:
        return []

    tail = s.tail(points)
    low, high = float(tail.min()), float(tail.max())

    if high == low:
        return [0.5] * len(tail)

    return [round((float(v) - low) / (high - low), 4) for v in tail]


def _trend(value) -> str:
    if value is None:
        return "flat"
    return "up" if value > 1e-4 else "down" if value < -1e-4 else "flat"


def _short(label: str) -> str:
    return label.split(" (")[0]


def _round(value, digits: int = 2):
    return None if value is None else round(float(value), digits)


# ---------------------------------------------------------------- 各パネル
def ticker_items(data: dict) -> list:
    items = []

    for label, unit, digits in cfg.SNAPSHOT_SERIES:
        s = data.get(label)

        if s is None or s.empty:
            continue

        change = mx._pct_change_n(s, 1)
        items.append({
            "label": _short(label),
            "value": mx._fmt(s.iloc[-1], unit, digits),
            "change": _round(change),
            "trend": _trend(change),
        })

    return items


def snapshot_rows(data: dict) -> list:
    rows = []

    for label, unit, digits in cfg.SNAPSHOT_SERIES:
        s = data.get(label)

        if s is None or s.empty:
            continue

        change = mx.period_return(s, 30)
        rows.append({
            "label": (label.replace(" ($B)", "")
                           .replace(" (%)", "")
                           .replace(" (bp)", "")),
            "value": mx._fmt(s.iloc[-1], unit, digits),
            "change": _round(change),
            "trend": _trend(change),
            "date": mx._last_date(s),
            "spark": _spark(s),
        })

    return rows


def kpi_cards(data: dict) -> list:
    specs = [
        (cfg.BTC, "$", 0),
        (cfg.VIX, "", 2),
        (cfg.DXY, "", 2),
        (cfg.STABLE, " B$", 1),
    ]
    cards = []

    for label, unit, digits in specs:
        s = data.get(label)

        if s is None or s.empty:
            continue

        change = mx.period_return(s, 7)
        cards.append({
            "label": _short(label),
            "value": mx._fmt(s.iloc[-1], unit, digits),
            "change": _round(change),
            "trend": _trend(change),
            "spark": _spark(s),
        })

    return cards


def heat_table(table: list) -> dict:
    return {
        "periods": [{"key": key, "label": label}
                    for key, label, _ in cfg.PERIOD_LABELS],
        "rows": [
            {
                "label": _short(row["label"]),
                "last": row["last"],
                "date": row["date"],
                "values": [
                    _round(row["values"].get(key))
                    for key, _, _ in cfg.PERIOD_LABELS
                ] + [_round(row["values"].get("all"))],
            }
            for row in table
        ],
    }


def status_block() -> dict:
    items = [
        {"label": _short(s["label"]), "ok": s["ok"],
         "title": f'{s["source"]}／{s["detail"]}'}
        for s in cfg.FETCH_STATUS
    ]
    failures = sum(not s["ok"] for s in cfg.FETCH_STATUS)
    cached = sum(s["source"] == "保存済みキャッシュ" for s in cfg.FETCH_STATUS)

    return {
        "summary": f"全{len(items)}系列／失敗{failures}／キャッシュ{cached}",
        "items": items,
    }


# ---------------------------------------------------------------- チャート
_UNITS = {
    cfg.BOND_VOL: " bp",
    cfg.HY: " %",
    cfg.M2: " B$",
    cfg.MMF: " B$",
    cfg.STABLE: " B$",
}


def _points(s: pd.Series, limit: int = 600) -> tuple[list, list]:
    if s is None or s.empty:
        return [], []

    if len(s) > limit:
        step = max(1, math.ceil((len(s) - 1) / (limit - 1)))
        sampled = s.iloc[::step]

        if sampled.index[-1] != s.index[-1]:
            sampled = pd.concat([sampled, s.iloc[[-1]]])
    else:
        sampled = s

    return ([d.strftime("%Y-%m-%d") for d in sampled.index],
            [round(float(v), 6) for v in sampled])


def chart_groups(data: dict) -> list:
    groups = []

    for spec in cfg.CHART_GROUPS:
        traces = []

        for item in spec["series"]:
            if len(item) == 2:
                label, color = item
                axis, width, dash, fill = "y", 1.6, "solid", False
            else:
                label, color, axis, width, dash, fill = item[:6]

            s = data.get(label)

            if s is None or s.empty:
                continue

            dates, values = _points(
                mx.normalize_100(s) if spec["normalize"] else s
            )

            if not dates:
                continue

            traces.append({
                "name": _short(label),
                "dates": dates,
                "values": values,
                "color": color,
                "axis": axis,
                "width": width,
                "dash": dash,
                "fill": fill,
                "unit": "" if spec["normalize"] else _UNITS.get(label, ""),
            })

        groups.append({
            "key": spec["key"],
            "label": spec["label"],
            "caption": spec["caption"],
            "is_flowworld": spec.get("is_flowworld", False),
            "normalize": spec["normalize"],
            "y1": spec["y1"],
            "y2": spec["y2"],
            "hline": spec["hline"],
            "traces": traces,
        })

    return groups


# ---------------------------------------------------------------- 全体
def build(data: dict, analysis: dict, updated_at: str, period: str,
          demo: bool = False) -> dict:
    import dash_flow

    flow = dash_flow.build_flow(data)
    total = analysis["total"]
    score = analysis["score"]

    return {
        "meta": {
            "updatedAt": updated_at,
            "period": period,
            "demo": bool(demo),
            "score": score,
            "total": total,
            "ratio": round(score / total, 6) if total else 0.0,
            "scorePercent": round(score / total * 100) if total else 0,
            "regime": analysis["regime_label"],
            "stress": analysis["stress_text"],
        },
        "ticker": ticker_items(data),
        "kpis": kpi_cards(data),
        "snapshot": snapshot_rows(data),
        "reasons": [{"text": text, "positive": bool(pos)}
                    for text, pos in analysis["reasons"]],
        "riskMetrics": [
            {
                "label": _short(m["label"]),
                "vol": mx._fmt(m["vol"], "%", 1),
                "mdd": mx._num(m["mdd"], "%", 1),
                "smaDev": mx._num(m["sma_dev"], "%", 1),
            }
            for m in analysis["risk_metrics"]
        ],
        "heat": heat_table(analysis["table"]),
        "groups": chart_groups(data),
        "flow": dash_flow_view(flow),
        "status": status_block(),
    }


def dash_flow_view(flow: dict) -> dict:
    return {
        "classes": flow["classes"],
        "regions": flow["regions"],
        "classColors": flow["class_colors"],
        "classScores": [
            _round(flow["class_scores"].get(name), 3)
            for name in flow["classes"]
        ],
        "regionScores": [
            {"region": name, "score": _round(flow["region_scores"].get(name), 3)}
            for name in flow["regions"]
        ],
        "matrix": [
            [
                {
                    "score": _round(cell["score"], 3),
                    "ret": _round(cell["return"]),
                    "count": cell["count"],
                }
                for cell in row
            ]
            for row in flow["matrix"]
        ],
        "rotation": {
            "labels": flow["rotation"]["labels"],
            "values": [round(v, 4) for v in flow["rotation"]["values"]],
        },
        "upDown": flow["up_down"],
        "sankey": flow["sankey"],
    }
