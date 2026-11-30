# Global Money Flow ── 資金フロー定点観測ボード

Yahoo Finance / FRED / DefiLlama の公開データから、世界の資金フロー・リスク・
流動性を1画面で眺めるダッシュボードです。APIキーは不要です。

```
データ取得(Python) → docs/data/latest.json → 静的HTML/JS(Chart.js) が描画
```

**Python はJSONを作るだけ。HTML・CSS・JS は生成のたびに作り直しません。**
この分離が、コードを短く保つための最大のポイントです。

---

## 1. 何が変わったか（旧 generate_dashboard.py との比較）

| 項目 | 旧版 | この版 |
|---|---|---|
| ファイル構成 | 1ファイル 約2,300行（79KB） | Python 7ファイル 約1,670行 ＋ 画面側 4ファイル 約790行 |
| Pythonの中身 | 計算＋HTML/CSS/JSが混在 | **計算だけ**（HTML/CSS/JSは専用ファイル） |
| グラフ | Plotly（同梱で約4.6MB） | Chart.js（CDN・約200KB） |
| データの受け渡し | HTMLに埋め込み | `docs/data/latest.json` |
| 過去データ | 毎回作り直し | `history.json` に積み上げ |
| 判定ロジック | 取得処理と混在 | `dash_metrics.py` に独立 |
| 1ファイルの最大行数 | 2,300行 | 500行（`docs/app.js`） |

**総行数はほぼ横ばいです。** 減ったのは「Pythonの中のHTML/CSS/JS」で、
それが `docs/` の専用ファイルに移りました。行数より効くのは次の3点です。

1. **HTML文字列の組み立てが消えた**
   Python側の見通しがよくなり、内側の引用符やブレースのエスケープ事故も起きない
2. **データと画面が分離した**
   画面の修正に再取得（数分）が不要。`docs/app.js` を1行直してPagesに上げるだけで反映される
3. **同じ形の繰り返しを関数に寄せた**
   KPIタイル・スナップショット行・ヒート表のセルは、どれも「系列＋単位＋桁数」の
   組み合わせなので1関数で足りる

`--inline` を付ければ旧版と同じ「1枚のHTML」も作れます（約350KB）。

## 2. ファイルの役割

```
generate.py            … 入口。JSONを書き出すだけ（約170行）
dash_config.py         … 銘柄・色・タブ定義・期間など設定の一元管理
dash_fetch.py          … Yahoo / FRED / DefiLlama の取得とキャッシュ
dash_metrics.py        … 指標計算と地合い判定（純粋関数のみ）
dash_flow.py           … マネーフロー概念モデル
dash_payload.py        … 画面に渡すJSONの組み立て
docs/index.html        … 画面の骨格
docs/style.css         … 見た目
docs/app.js            … 描画（Chart.js）
docs/data/latest.json  … 当日のデータ（Actionsが自動更新）
docs/data/history.json … 日次のスコア蓄積
```

### 「設定を変えたい」とき

| やりたいこと | 触る場所 |
|---|---|
| 銘柄を足す | `dash_config.py` の `WORLD_INDEX_TICKERS` |
| タブを足す | `dash_config.py` の `CHART_GROUPS` |
| 色を変える | `dash_config.py` の `WORLD_COLORS` / `docs/style.css` |
| 判定の条件を変える | `dash_metrics.py` の `score_regime()` |
| パネルを足す | `dash_payload.py` に項目を追加 → `docs/app.js` で描画 |

---

## 3. 使い方

### ローカルで試す（ネットワーク不要）

```bash
pip install -r requirements.txt
python generate.py --demo
python -m http.server 8000 --directory docs
```

`http://localhost:8000` を開くと確認できます。

### 単一HTMLで配る

```bash
python generate.py --demo --inline --output 見本.html
```

JSON・CSS・JSを1枚に埋め込むので、メール添付や社内共有に便利です。

### 実データで更新

```bash
python generate.py
```

`docs/data/latest.json` と `history.json` が更新されます。

---

## 4. GitHub で毎日自動更新する

1. リポジトリに全ファイルをアップロード
2. **Actions** タブ →「Build and Deploy Global Money Flow」→ **Run workflow**
3. **Settings → Pages** で Source を **GitHub Actions** にする

以降は毎日 23:00 UTC（日本時間 8:00）に自動更新されます。

### なぜ Actions の画面にURLが出るのか

Pages の配信方法は2通りあり、**URLの表示場所が変わります**。

| Pages の Source | 動き | URLが出る場所 |
|---|---|---|
| Deploy from a branch | GitHubが勝手に配信 | Settings → Pages のみ |
| **GitHub Actions** | 自分のworkflowが配信 | **Actionsのdeployジョブにも表示** |

workflow内の `actions/deploy-pages` が「公開したURL」を出力（`page_url`）として
返し、それを `environment.url` に設定しているため、実行画面の deploy ジョブに
リンクとして表示されます。**表示されるのは「Actions方式で配信している証拠」**で、
不具合ではありません。

---

## 5. 注意

このボードのフロー図・スコアは**参考値**です。

- フロー図は価格モメンタムを合成した**概念モデル**で、実測の資金移動額ではありません
- 地合いスコアは「比較可能な項目のうち何割がリスクオン寄りか」を数えただけです
- 投資助言ではありません
