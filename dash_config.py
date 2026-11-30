#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""設定・共有状態の一元管理（旧 generate_dashboard.py の A/F 章）。

* 銘柄・色・期間の追加変更はこのファイルだけ触る
* FETCH_STATUS は各モジュールから record() で追記する
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pandas as pd

JST = timezone(timedelta(hours=9))

DEFAULT_LOOKBACK_DAYS = 730
DEFAULT_OUTPUT = os.path.join("public", "index.html")
CACHE_DIR = os.path.join("data", "cache")

LOOKBACK_DAYS = DEFAULT_LOOKBACK_DAYS
START_DATE = (
    datetime.now(JST) - timedelta(days=DEFAULT_LOOKBACK_DAYS)
).strftime("%Y-%m-%d")

FRED_CSV_URL = (
    "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
)
FRED_TXT_URL = (
    "https://fred.stlouisfed.org/data/{series_id}.txt"
)
DEFILLAMA_STABLECOIN_URL = (
    "https://stablecoins.llama.fi/stablecoincharts/all"
)

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/csv,text/plain,text/html,application/json,*/*",
    "Accept-Language": "en-US,en;q=0.9",
}

# ---------- 共有状態: 取得結果の記録 ----------
FETCH_STATUS: list[dict] = []


def record(label: str, source: str, ok: bool, detail: str = "") -> None:
    FETCH_STATUS.append({
        "label": label,
        "source": source,
        "ok": bool(ok),
        "detail": detail or ("正常に取得" if ok else "取得失敗"),
    })


def configure_window(lookback_days: int) -> None:
    """CLI指定の取得期間から START_DATE を再計算する。"""
    global START_DATE, LOOKBACK_DAYS

    if lookback_days < 30:
        raise ValueError("--lookback-days は30以上を指定してください")

    LOOKBACK_DAYS = int(lookback_days)
    START_DATE = (
        datetime.now(JST) - timedelta(days=LOOKBACK_DAYS)
    ).strftime("%Y-%m-%d")


def start_ts() -> pd.Timestamp:
    return pd.Timestamp(START_DATE)


# ---------- 指標ラベル ----------
BTC = "ビットコイン (BTC)"
SPX = "米国株 (S&P 500)"
N225 = "日本株 (日経平均)"
SX5E = "欧州株 (EURO STOXX 50)"
GOLD = "ゴールド (Gold)"

DXY = "米ドル指数 (DXY)"
VIX = "VIX (株式恐怖指数)"
M2 = "米国M2 ($B)"
MMF = "米国MMF残高 ($B)"
HY = "ハイイールド債スプレッド (%)"
BOND_VOL = "米国債ボラティリティ (bp)"
STABLE = "ステーブルコイン時価総額 ($B)"

TLT = "米長期債 (TLT)"
IEF = "米中期債 (IEF)"
HYG = "ハイイールド債 (HYG)"
LQD = "投資適格債 (LQD)"
VNQ = "不動産 (VNQ)"
EEM = "新興国株式 (EEM)"
EFA = "先進国株式 ex-US (EFA)"
WTI = "原油 WTI (CL=F)"

RISK_ASSETS: list[tuple[str, str]] = [
    ("BTC", BTC),
    ("SPX", SPX),
    ("N225", N225),
    ("SX5E", SX5E),
    ("GOLD", GOLD),
]

RISK_TICKERS = {
    "BTC": "BTC-USD",
    "SPX": "^GSPC",
    "N225": "^N225",
    "SX5E": "^STOXX50E",
    "GOLD": "GC=F",
}

WORLD_INDEX_TICKERS: dict[str, str] = {
    "英国 (FTSE 100)": "^FTSE",
    "ドイツ (DAX)": "^GDAXI",
    "中国 (上海総合)": "000001.SS",
    "香港 (ハンセン)": "^HSI",
    "インド (Nifty 50)": "^NSEI",
    "ブラジル (BOVESPA)": "^BVSP",
    "オーストラリア (ASX)": "^AORD",
    "カナダ (TSX)": "^GSPTSE",
}

ASSET_CLASS_TICKERS: dict[str, str] = {
    TLT: "TLT",
    IEF: "IEF",
    HYG: "HYG",
    LQD: "LQD",
    VNQ: "VNQ",
    EEM: "EEM",
    EFA: "EFA",
    WTI: "CL=F",
}

WORLD_COLORS = [
    "#2dd4bf",
    "#a78bfa",
    "#f97316",
    "#f472b6",
    "#84cc16",
    "#eab308",
    "#22d3ee",
    "#c084fc",
]

ETF_COLORS = [
    "#818cf8",
    "#a5b4fc",
    "#fb923c",
    "#2dd4bf",
    "#f472b6",
    "#84cc16",
    "#38bdf8",
    "#fbbf24",
]

PERIOD_LABELS = [
    ("1w", "1週間", 7),
    ("1m", "1ヶ月", 30),
    ("3m", "3ヶ月", 91),
    ("6m", "6ヶ月", 182),
    ("1y", "1年", 365),
    ("2y", "2年", 730),
]


# ---------- チャートタブの定義（旧 F 章） ----------
# リスク資産タブは BTC + 米日欧株 + 世界指数8本 = 12系列。
# ゴールドはフロー、スナップショット、期間別表に表示する。
RISK_CHART_SERIES = [
    (BTC, "#f7931a"),
    (SPX, "#38bdf8"),
    (N225, "#fb7185"),
    (SX5E, "#a78bfa"),
] + list(zip(WORLD_INDEX_TICKERS.keys(), WORLD_COLORS))

CHART_GROUPS: list[dict] = [
    {
        "key": "flowworld",
        "label": "マネーフロー",
        "caption": (
            "1ヶ月モメンタム＋マクロ指標の概念モデル"
            "／実測資金フローではありません"
        ),
        "series": [],
        "normalize": False,
        "is_flowworld": True,
        "y1": "",
        "y2": None,
        "hline": None,
    },
    {
        "key": "risk",
        "label": "リスク資産",
        "caption": (
            "12系列／取得開始時点=100"
            "／各指数の現地通貨建てリターン"
        ),
        "series": RISK_CHART_SERIES,
        "normalize": True,
        "y1": "指数（取得開始時点=100）",
        "y2": None,
        "hline": 100.0,
    },
    {
        "key": "stress",
        "label": "ストレス",
        "caption": (
            "DXY・VIX・債券ボラ代理・HY"
            "／右軸は異なる単位の参考比較"
        ),
        "series": [
            (DXY, "#e9eefa", "y", 2.2, "solid", False),
            (VIX, "#fb7185", "y2", 1.8, "dot", False),
            (BOND_VOL, "#a78bfa", "y2", 1.8, "solid", False),
            (HY, "#fb923c", "y2", 1.8, "dash", False),
        ],
        "normalize": False,
        "y1": "DXY",
        "y2": "VIX / 債券ボラ bp / HY %",
        "hline": None,
    },
    {
        "key": "liquidity",
        "label": "流動性",
        "caption": (
            "M2・MMF・ステーブルコイン"
            "／取得開始時点=100／実額は右の一覧"
        ),
        "series": [
            (M2, "#22d3ee"),
            (MMF, "#818cf8"),
            (STABLE, "#34d399"),
        ],
        "normalize": True,
        "y1": "指数（取得開始時点=100）",
        "y2": None,
        "hline": 100.0,
    },
    {
        "key": "assetclass",
        "label": "資産クラス",
        "caption": "ETF・原油8系列／取得開始時点=100",
        "series": list(zip(ASSET_CLASS_TICKERS.keys(), ETF_COLORS)),
        "normalize": True,
        "y1": "指数（取得開始時点=100）",
        "y2": None,
        "hline": 100.0,
    },
]

SNAPSHOT_SERIES: list[tuple[str, str, int]] = [
    (BTC, "", 0),
    (SPX, "", 0),
    (N225, "", 0),
    (SX5E, "", 0),
    (GOLD, "", 0),
    (DXY, "", 1),
    (VIX, "", 2),
    (HY, " %", 2),
    (BOND_VOL, " bp", 1),
    (STABLE, " B$", 1),
    (M2, " B$", 0),
    (MMF, " B$", 0),
] + [
    (label, "", 0)
    for label in WORLD_INDEX_TICKERS
] + [
    (label, "", 2)
    for label in ASSET_CLASS_TICKERS
]
