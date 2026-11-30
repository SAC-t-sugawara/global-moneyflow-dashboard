#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外部データ取得（Yahoo Finance / FRED / DefiLlama）。

方針:
    * 1本落ちても全体を止めない（欠損として記録する）
    * 取得失敗時は前回キャッシュを使い、それも無ければ空系列
    * GitHub Actions等の共有IP環境ではFREDがタイムアウトしやすいため、
      タイムアウト・リトライ回数・待機間隔を拡大している
"""
from __future__ import annotations

import html as html_lib
import io
import math
import os
import re
import time

import pandas as pd
import requests

import dash_config as cfg
import dash_metrics as mx


# ---------------------------------------------------------------- Yahoo
# GitHub Actions等の共有IPではレート制限に当たりやすいため、
# リトライ回数と待機間隔を拡大（デフォルト5回・8秒）。
def fetch_yf_series(label: str, ticker: str, retries: int = 5,
                    wait: float = 8.0) -> pd.Series:
    try:
        import yfinance as yf
    except ImportError:
        cfg.record(label, "Yahoo Finance", False, "yfinance 未インストール")
        print("[WARN] yfinance が未インストールです")
        return mx.empty_series()

    last_error = "データが空です"

    for attempt in range(1, retries + 1):
        try:
            history = yf.Ticker(ticker).history(
                start=cfg.START_DATE, auto_adjust=True
            )

            if (history is None or history.empty
                    or "Close" not in history.columns):
                raise ValueError("終値データが空です")

            s = mx._clean(history["Close"])
            s = s[s.index >= cfg.start_ts()]

            if s.empty:
                raise ValueError("取得期間内に有効なデータがありません")

            print(f"[ OK ] Yahoo {ticker}: {len(s)} 件")
            cfg.record(label, "Yahoo Finance", True)
            return s

        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            print(f"[WARN] Yahoo {ticker}: {last_error} ({attempt}/{retries})")

        if attempt < retries:
            time.sleep(wait * attempt)

    cfg.record(label, "Yahoo Finance", False,
               f"{retries}回試行して失敗: {last_error[:100]}")
    return mx.empty_series()


# ---------------------------------------------------------------- FRED
# FREDはGitHub Actionsの共有IPからアクセスすると、
# ReadTimeoutが頻発するため、タイムアウト・リトライ・待機を拡大している。
def _parse_fred_csv(text: str) -> pd.Series:
    text = text.lstrip("\ufeff \r\n\t")
    first = text.splitlines()[0] if text else ""

    if not first.lower().startswith(("observation_date", "date,")):
        raise ValueError("FRED CSV形式ではありません")

    frame = pd.read_csv(io.StringIO(text))

    if frame.shape[1] < 2:
        raise ValueError("FRED CSVの列数が不足しています")

    dates = pd.to_datetime(frame.iloc[:, 0], errors="coerce")
    values = pd.to_numeric(frame.iloc[:, 1], errors="coerce")

    return mx._clean(pd.Series(values.to_numpy(), index=dates))


def _parse_fred_table(text: str) -> pd.Series:
    """FREDテキスト／HTML表から日付・値の行だけを抽出する。"""
    chunks = re.split(r"(?i)</?tr[^>]*>|\n", text)
    pattern = re.compile(
        r"^\s*(\d{4}-\d{2}-\d{2})\s+(-?\d+(?:\.\d+)?)\s*$"
    )
    records: dict[pd.Timestamp, float] = {}

    for chunk in chunks:
        line = html_lib.unescape(re.sub(r"<[^>]+>", " ", chunk))
        match = pattern.match(line)

        if match:
            records[pd.Timestamp(match.group(1))] = float(match.group(2))

    if not records:
        raise ValueError("FREDテキストからデータを抽出できません")

    return mx._clean(pd.Series(records, dtype=float))


def _cache_path(series_id: str) -> str:
    return os.path.join(cfg.CACHE_DIR, f"{series_id}.csv")


def _read_cache_all(series_id: str) -> pd.Series:
    path = _cache_path(series_id)

    if not os.path.exists(path):
        return mx.empty_series()

    try:
        frame = pd.read_csv(path, index_col=0)

        if frame.empty or frame.shape[1] == 0:
            return mx.empty_series()

        return mx._clean(frame.iloc[:, 0])

    except Exception as exc:
        print(f"[WARN] cache read {series_id}: {type(exc).__name__}: {exc}")
        return mx.empty_series()


def _save_cache(series_id: str, s: pd.Series) -> None:
    """既存キャッシュと結合し、過去の保存済みデータを維持する。"""
    try:
        os.makedirs(cfg.CACHE_DIR, exist_ok=True)
        merged = mx._clean(pd.concat([_read_cache_all(series_id), s]))

        frame = pd.DataFrame({series_id: merged})
        frame.index.name = "observation_date"
        frame.to_csv(_cache_path(series_id))

    except Exception as exc:
        print(f"[WARN] cache write {series_id}: {exc}")


def fetch_fred(series_id: str, label: str | None = None,
               attempts_csv: int = 5, attempts_txt: int = 3,
               timeout: int = 60) -> pd.Series:
    label = label or series_id
    last_error = "unknown"

    endpoints = [
        ("FRED CSV", cfg.FRED_CSV_URL, _parse_fred_csv, attempts_csv),
        ("FRED テキスト", cfg.FRED_TXT_URL, _parse_fred_table, attempts_txt),
    ]
    headers = {**cfg.HTTP_HEADERS, "Referer": "https://fred.stlouisfed.org/"}

    for source, url_template, parser, attempts in endpoints:
        for attempt in range(1, attempts + 1):
            try:
                response = requests.get(
                    url_template.format(series_id=series_id),
                    headers=headers, timeout=timeout,
                )
                response.raise_for_status()

                full = parser(response.text)
                s = full[full.index >= cfg.start_ts()]

                if s.empty:
                    raise ValueError("取得期間内にデータがありません")

                _save_cache(series_id, full)

                detail = ("正常に取得" if source == "FRED CSV"
                          else "CSV取得失敗後、テキスト形式で取得")
                cfg.record(label, source, True, detail)

                print(f"[ OK ] {source} {series_id}: {len(s)} 件")
                return s

            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                print(f"[WARN] {source} {series_id}: {last_error} "
                      f"({attempt}/{attempts})")

                if attempt < attempts:
                    # 待機間隔を拡大（6秒 × attempt番号）
                    time.sleep(6.0 * attempt)

    cached = _read_cache_all(series_id)

    if not cached.empty:
        cached = cached[cached.index >= cfg.start_ts()]
        print(f"[ OK ] FRED(cache) {series_id}: {len(cached)} 件（保存済み）")
        cfg.record(label, "保存済みキャッシュ", True,
                   f"最新取得に失敗したため前回データを表示（{last_error[:40]}）")
        return cached

    print(f"[WARN] FRED {series_id} の取得に完全に失敗しました。スキップします。")
    cfg.record(label, "FRED", False, f"取得失敗（スキップ継続）: {last_error[:60]}")
    return mx.empty_series()


# ---------------------------------------------------------------- DefiLlama
def fetch_stablecoin_mcap() -> pd.Series:
    """USD換算時価総額を十億ドル単位で取得する。"""
    try:
        # タイムアウトを60秒に拡大
        response = requests.get(cfg.DEFILLAMA_STABLECOIN_URL,
                                headers=cfg.HTTP_HEADERS, timeout=60)
        response.raise_for_status()

        rows = response.json()

        if not isinstance(rows, list):
            raise ValueError("DefiLlamaの応答形式が不正です")

        records: dict[pd.Timestamp, float] = {}

        for row in rows:
            if not isinstance(row, dict):
                continue

            try:
                date = pd.to_datetime(int(row["date"]), unit="s",
                                      utc=True).tz_convert(None).normalize()
            except (KeyError, TypeError, ValueError, OverflowError):
                continue

            amount = None
            usd_values = row.get("totalCirculatingUSD")

            if isinstance(usd_values, dict):
                valid = []

                for value in usd_values.values():
                    try:
                        numeric = float(value)
                    except (TypeError, ValueError):
                        continue

                    if math.isfinite(numeric) and numeric >= 0:
                        valid.append(numeric)

                if valid:
                    amount = sum(valid)

            if amount is None:
                raw = (row.get("totalCirculating") or {}).get("peggedUSD")

                if raw is not None:
                    try:
                        amount = float(raw)
                    except (TypeError, ValueError):
                        amount = None

            if amount is None or not math.isfinite(amount) or amount <= 0:
                continue

            records[date] = amount / 1e9

        s = mx._clean(pd.Series(records, dtype=float))
        s = s[s.index >= cfg.start_ts()]

        if s.empty:
            raise ValueError("取得期間内に有効なデータがありません")

        cfg.record(cfg.STABLE, "DefiLlama", True)
        print(f"[ OK ] DefiLlama: {len(s)} 件")
        return s

    except Exception as exc:
        cfg.record(cfg.STABLE, "DefiLlama", False,
                   f"{type(exc).__name__}: {str(exc)[:100]}")
        print(f"[WARN] DefiLlama: {exc}")
        return mx.empty_series()


# ---------------------------------------------------------------- まとめ
def collect_data(demo: bool = False) -> dict[str, pd.Series]:
    if demo:
        print("[INFO] デモモード: ネットワークを使わず生成します")
        import dash_demo
        data = dash_demo.demo_data()

        for label, s in data.items():
            cfg.record(label, "デモデータ", not s.empty,
                       "実際の市場データではありません" if not s.empty
                       else "指定期間内にデモ観測日がありません")

        return data

    data: dict[str, pd.Series] = {}

    for key, label in cfg.RISK_ASSETS:
        data[label] = fetch_yf_series(label, cfg.RISK_TICKERS[key])

    data[cfg.DXY] = fetch_yf_series(cfg.DXY, "DX-Y.NYB")
    data[cfg.VIX] = fetch_yf_series(cfg.VIX, "^VIX")

    for label, ticker in cfg.WORLD_INDEX_TICKERS.items():
        data[label] = fetch_yf_series(label, ticker)

    for label, ticker in cfg.ASSET_CLASS_TICKERS.items():
        data[label] = fetch_yf_series(label, ticker)

    data[cfg.M2] = fetch_fred("WM2NS", cfg.M2)

    # FRED MMMFFAQ027S: 百万ドル → 十億ドル
    data[cfg.MMF] = fetch_fred("MMMFFAQ027S", cfg.MMF) / 1000.0

    data[cfg.HY] = fetch_fred("BAMLH0A0HYM2", cfg.HY)

    y10 = fetch_fred("DGS10", "米10年債利回り")
    data[cfg.BOND_VOL] = mx._bond_vol(y10)

    data[cfg.STABLE] = fetch_stablecoin_mcap()

    return data
