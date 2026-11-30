#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""系列の正規化・指標計算・自動分析（旧 D/E 章）。"""
from __future__ import annotations

import math
import pandas as pd

import dash_config as cfg


def empty_series() -> pd.Series:
    """キャッシュ未取得など各所で使う空の datetime 系列。"""
    return pd.Series(dtype=float, index=pd.DatetimeIndex([]))


def _clean(s) -> pd.Series:
    """数値・日付インデックスを正規化し、欠損・無限値を除去する。"""
    if s is None or s.empty:
        return pd.Series(dtype=float)

    index = pd.DatetimeIndex(
        pd.to_datetime(s.index, errors="coerce")
    )

    if index.tz is not None:
        index = index.tz_localize(None)

    values = pd.to_numeric(s, errors="coerce").to_numpy(dtype=float)
    result = pd.Series(values, index=index.normalize(), dtype=float)

    result = result[~result.index.isna()].dropna()
    result = result[result.map(math.isfinite)]
    result = result[~result.index.duplicated(keep="last")]

    return result.sort_index()


def normalize_100(s: pd.Series) -> pd.Series:
    if s is None or s.empty:
        return pd.Series(dtype=float)

    first = float(s.iloc[0])

    if not math.isfinite(first) or first == 0:
        return pd.Series(dtype=float)

    return s / first * 100.0


def _pct_change_n(s, periods: int):
    if s is None or s.empty or periods < 1 or len(s) <= periods:
        return None

    base = float(s.iloc[-1 - periods])
    latest = float(s.iloc[-1])

    if not math.isfinite(base) or base == 0:
        return None

    result = (latest / base - 1.0) * 100.0
    return result if math.isfinite(result) else None


def _prior_point(s, days: int):
    if s is None or len(s) < 2:
        return None

    target = s.index[-1] - pd.Timedelta(days=days)
    prior = s[s.index <= target]

    if prior.empty:
        return None

    tolerance = max(days * 0.35, 10)

    if (target - prior.index[-1]).days > tolerance:
        return None

    return float(prior.iloc[-1])


def period_return(s, days: int):
    base = _prior_point(s, days)

    if base is None or base == 0 or s is None or s.empty:
        return None

    result = (float(s.iloc[-1]) / base - 1.0) * 100.0
    return result if math.isfinite(result) else None


def period_change_abs(s, days: int):
    base = _prior_point(s, days)

    if base is None or s is None or s.empty:
        return None

    result = float(s.iloc[-1]) - base
    return result if math.isfinite(result) else None


def annualized_vol(s: pd.Series, window: int = 60, annual_periods: int = 252):
    if s is None or len(s) < window + 1:
        return None

    returns = s.pct_change(fill_method=None).dropna().tail(window)

    if len(returns) < 2:
        return None

    value = float(returns.std() * math.sqrt(annual_periods) * 100.0)
    return value if math.isfinite(value) else None


def max_drawdown(s: pd.Series):
    if s is None or len(s) < 5:
        return None

    peaks = s.cummax()
    drawdowns = (s / peaks - 1.0) * 100.0

    value = float(drawdowns.min())
    return value if math.isfinite(value) else None


def deviation_from_sma(s: pd.Series, window: int = 200):
    if s is None or len(s) < window:
        return None

    average = float(s.tail(window).mean())

    if average == 0 or not math.isfinite(average):
        return None

    return (float(s.iloc[-1]) / average - 1.0) * 100.0


def _bond_vol(y10: pd.Series) -> pd.Series:
    """米10年債利回りの日次変化の20観測標準偏差、単位bp。

    ICE BofA MOVE指数そのものではない。
    """
    if y10 is None or y10.empty:
        return pd.Series(dtype=float)

    changes_bp = y10.diff() * 100.0

    return _clean(
        changes_bp.rolling(window=20, min_periods=10).std()
    )


def _last_date(s) -> str:
    if s is None or s.empty:
        return "—"

    return s.index[-1].strftime("%Y-%m-%d")


def _fmt(value, unit: str = "", digits=None) -> str:
    if value is None or not math.isfinite(float(value)):
        return "—"

    value = float(value)

    if digits is None:
        absolute = abs(value)
        digits = 0 if absolute >= 1000 else 1 if absolute >= 10 else 2

    return f"{value:,.{digits}f}{unit}"


def _num(value, unit: str = "", digits: int = 1) -> str:
    if value is None or not math.isfinite(float(value)):
        return "—"

    return f"{float(value):+,.{digits}f}{unit}"


# ---------- 自動分析（旧 E 章） ----------
def score_regime(data: dict):
    """比較可能な項目だけを分母に含める。

    データ不足の項目を自動的に減点しない。
    """
    reasons: list[tuple[str, bool]] = []

    def add(text: str, positive: bool) -> None:
        reasons.append((text, bool(positive)))

    spx = data.get(cfg.SPX)
    deviation = deviation_from_sma(spx, 200)

    if deviation is not None:
        add(
            f"S&P 500 の200観測移動平均乖離は {deviation:+.1f}%",
            deviation > 0,
        )

    vix = data.get(cfg.VIX)

    if vix is not None and not vix.empty:
        value = float(vix.iloc[-1])
        add(f"VIX は {value:.1f}。20未満を低警戒として評価", value < 20)

    hy = data.get(cfg.HY)

    if hy is not None and not hy.empty:
        value = float(hy.iloc[-1])
        add(f"HYスプレッドは {value:.2f}%。4%未満を良好として評価", value < 4)

    change = period_return(data.get(cfg.DXY), 30)

    if change is not None:
        add(f"ドル指数の1ヶ月変化は {change:+.2f}%", change < 0)

    change = period_return(data.get(cfg.STABLE), 30)

    if change is not None:
        add(
            f"ステーブルコイン時価総額の1ヶ月変化は {change:+.2f}%",
            change > 0,
        )

    change = period_change_abs(data.get(cfg.M2), 91)

    if change is not None:
        add(f"米国M2の3ヶ月変化は {change:+,.0f} B$", change > 0)

    change = period_change_abs(data.get(cfg.MMF), 91)

    if change is not None:
        add(f"米国MMF残高の3ヶ月変化は {change:+,.0f} B$", change < 0)

    total = len(reasons)
    score = sum(1 for _, positive in reasons if positive)

    if total == 0:
        return (
            "判定不能",
            0,
            0,
            [("判定に必要なデータが不足しています。", False)],
        )

    ratio = score / total

    if ratio >= 0.7:
        label = "リスクオン"
    elif ratio >= 0.4:
        label = "中立"
    else:
        label = "リスクオフ"

    return label, score, total, reasons


def _level_comment(vix, hy) -> str:
    comments = []

    if vix is not None:
        if vix >= 30:
            comments.append("VIXは30以上で強い警戒")
        elif vix >= 20:
            comments.append("VIXは20以上でやや警戒")
        else:
            comments.append("VIXは20未満で比較的落ち着いた水準")

    if hy is not None:
        if hy >= 6:
            comments.append("HYスプレッドは6%以上で信用不安が強い")
        elif hy >= 4:
            comments.append("HYスプレッドは4%以上で信用リスクに注意")
        else:
            comments.append("HYスプレッドは4%未満")

    return (
        "。".join(comments) + "。"
        if comments
        else "ストレス指標のデータが不足しています。"
    )


def build_performance_table(data: dict) -> list:
    specs = [
        (cfg.BTC, "", 0),
        (cfg.SPX, "", 0),
        (cfg.N225, "", 0),
        (cfg.SX5E, "", 0),
        (cfg.GOLD, "", 0),
        (cfg.STABLE, " B$", 1),
        (cfg.M2, " B$", 0),
        (cfg.MMF, " B$", 0),
    ]

    rows = []

    for label, unit, digits in specs:
        s = data.get(label)

        if s is None or s.empty:
            continue

        values = {
            key: period_return(s, days)
            for key, _, days in cfg.PERIOD_LABELS
        }
        values["all"] = _pct_change_n(s, len(s) - 1)

        rows.append({
            "label": label,
            "last": _fmt(s.iloc[-1], unit, digits),
            "date": _last_date(s),
            "values": values,
        })

    return rows


def build_analysis(data: dict) -> dict:
    label, score, total, reasons = score_regime(data)

    def latest(name: str):
        s = data.get(name)
        return float(s.iloc[-1]) if s is not None and not s.empty else None

    risk_metrics = []

    for name in (cfg.SPX, cfg.BTC, cfg.N225):
        s = data.get(name)

        if s is None or s.empty:
            continue

        risk_metrics.append({
            "label": name,
            "vol": annualized_vol(
                s, annual_periods=365 if name == cfg.BTC else 252
            ),
            "mdd": max_drawdown(s),
            "sma_dev": deviation_from_sma(s),
        })

    return {
        "regime_label": label,
        "score": score,
        "total": total,
        "reasons": reasons,
        "stress_text": _level_comment(latest(cfg.VIX), latest(cfg.HY)),
        "risk_metrics": risk_metrics,
        "table": build_performance_table(data),
    }
