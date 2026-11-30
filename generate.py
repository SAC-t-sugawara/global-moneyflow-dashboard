#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Global Money Flow — データ生成の入口。

使い方:
    python generate.py                    # 実データを取得して docs/data を更新
    python generate.py --demo             # ダミーデータで確認
    python generate.py --demo --inline    # 単一HTMLのお試し版を出力

設計:
    Python は docs/data/latest.json と history.json を作るだけ。
    HTML/CSS/JS は docs/ に置いた静的ファイルで、生成のたびには書き換えない。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from datetime import datetime

import dash_config as cfg
import dash_fetch
import dash_metrics as mx
import dash_payload


DATA_DIR = os.path.join("docs", "data")
HISTORY_LIMIT = 400


def _dump(path: str, payload: dict) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    temporary = path + ".tmp"

    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False,
                  allow_nan=False, separators=(",", ":"))

    os.replace(temporary, path)


def _history_point(payload: dict) -> dict:
    meta = payload["meta"]
    btc = next((row for row in payload["snapshot"]
                if row["label"].startswith("ビットコイン")), None)

    return {
        "date": datetime.now(cfg.JST).strftime("%Y-%m-%d"),
        "score": meta["scorePercent"],
        "regime": meta["regime"],
        "flowUp": round(payload["flow"]["upDown"]["up"], 3),
        "flowDown": round(payload["flow"]["upDown"]["down"], 3),
        "btc": btc["value"] if btc else None,
    }


def _append_history(point: dict) -> list:
    path = os.path.join(DATA_DIR, "history.json")
    history = []

    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as handle:
                loaded = json.load(handle)
            history = loaded if isinstance(loaded, list) else []
        except (OSError, json.JSONDecodeError):
            history = []

    history = [row for row in history if row.get("date") != point["date"]]
    history.append(point)

    return history[-HISTORY_LIMIT:]


def generate(demo: bool = False, inline: bool = False,
             output: str | None = None) -> str:
    cfg.FETCH_STATUS.clear()

    data = dash_fetch.collect_data(demo=demo)
    analysis = mx.build_analysis(data)

    now = datetime.now(cfg.JST)
    payload = dash_payload.build(
        data,
        analysis,
        updated_at=now.strftime("%Y-%m-%d %H:%M JST"),
        period=f"{cfg.START_DATE} 〜 {now.strftime('%Y-%m-%d')}",
        demo=demo,
    )

    if inline:
        return _write_inline(payload, output or "見本.html")

    _dump(os.path.join(DATA_DIR, "latest.json"), payload)

    history = _append_history(_history_point(payload))
    _dump(os.path.join(DATA_DIR, "history.json"), history)

    failures = sum(not item["ok"] for item in cfg.FETCH_STATUS)
    print(f"[DONE] docs/data を更新（取得失敗 {failures} 件）")
    print(f"[INFO] {payload['meta']['regime']} "
          f"{payload['meta']['score']}/{payload['meta']['total']}")

    return os.path.join(DATA_DIR, "latest.json")


def _write_inline(payload: dict, output: str) -> str:
    """JSONをHTMLに埋め込み、単体で開けるお試し版を作る。"""
    template_path = os.path.join("docs", "index.html")

    with open(template_path, encoding="utf-8") as handle:
        document = handle.read()

    with open(os.path.join("docs", "style.css"), encoding="utf-8") as handle:
        css = handle.read()

    with open(os.path.join("docs", "app.js"), encoding="utf-8") as handle:
        js = handle.read()

    data_text = json.dumps(payload, ensure_ascii=False, allow_nan=False,
                           separators=(",", ":"))

    document = document.replace(
        '<link rel="stylesheet" href="style.css">',
        f"<style>{css}</style>",
    )
    document = document.replace(
        '<script src="app.js"></script>',
        f"<script>window.DASH_DATA={data_text};</script><script>{js}</script>",
    )

    with open(output, "w", encoding="utf-8") as handle:
        handle.write(document)

    size_kb = os.path.getsize(output) / 1024
    print(f"[DONE] {output} ({size_kb:,.0f} KB) 単体で開けます")
    return output


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Global Money Flow データ生成"
    )
    parser.add_argument("--demo", action="store_true",
                        help="ダミーデータで生成（ネットワーク不要）")
    parser.add_argument("--inline", action="store_true",
                        help="JSONとCSS/JSを埋め込んだ単一HTMLを出力")
    parser.add_argument("--output", default=None,
                        help="--inline の出力先ファイル名")
    parser.add_argument("--lookback-days", type=int,
                        default=cfg.DEFAULT_LOOKBACK_DAYS,
                        help="取得期間の暦日数（30以上）")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)

    try:
        cfg.configure_window(args.lookback_days)
        generate(demo=args.demo, inline=args.inline, output=args.output)
    except Exception:
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
