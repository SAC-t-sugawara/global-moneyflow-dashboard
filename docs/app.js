/* Global Money Flow — 描画層（Plotly完全再現版）
 *
 * 入力は data/latest.json（または window.DASH_DATA）。
 * グラフは Plotly.js（CDN）を使用。
 */
"use strict";

const FONT = "'Hiragino Kaku Gothic ProN','Hiragino Sans',"
  + "'Yu Gothic UI','Meiryo','Noto Sans JP',sans-serif";

const state = {
  data: null,
  tab: 0,
  period: "ALL",
  auto: true,
  hover: false,
  rendered: {},
  jobs: {},
  switchToken: 0
};

const CONFIG = {
  displayModeBar: false,
  responsive: false,
  scrollZoom: true,
  doubleClick: "reset"
};

const el = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => (
  { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]
));

/* ---------------------------------------------------------------- 読み込み */
async function loadData() {
  if (window.DASH_DATA) return window.DASH_DATA;

  const res = await fetch("data/latest.json", { cache: "no-store" });
  if (!res.ok) throw new Error("data/latest.json を読めませんでした");
  return res.json();
}

function nextPaint() {
  return new Promise(function(resolve) {
    requestAnimationFrame(function() {
      requestAnimationFrame(resolve);
    });
  });
}

function hexToRgba(hex, alpha) {
  const clean = String(hex).replace("#", "");
  if (!/^[0-9a-fA-F]{6}$/.test(clean)) {
    return "rgba(56,189,248," + alpha + ")";
  }
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return "rgba(" + r + "," + g + "," + b + "," + alpha + ")";
}

function dimensions(el) {
  return {
    width: Math.max(1, el.clientWidth),
    height: Math.max(1, el.clientHeight)
  };
}

/* ---------------------------------------------------------------- ヘッダー */
function renderHeader(meta) {
  el("updatedAt").textContent = meta.updatedAt;
  el("periodText").textContent = "観測期間 " + meta.period;
  el("demoBadge").innerHTML = meta.demo
    ? '<span class="demoBadge">DEMO</span>' : "";

  const foot = meta.demo
    ? "デモ数値：実際の市場データではありません"
    : "Yahoo Finance ／ FRED ／ DefiLlama";
  el("footSource").textContent = foot;
}

/* ---------------------------------------------------------------- ティッカー */
function renderTicker(items) {
  if (!items.length) {
    el("tape").innerHTML = "<span>市場データを取得できませんでした</span>";
    return;
  }

  const one = items.map((item) => {
    const trend = item.trend === "up" ? "up" : item.trend === "down" ? "down" : "flat";
    const sign = item.change > 0 ? "+" : "";
    const changeText = item.change === null ? "—"
      : sign + Number(item.change).toFixed(2) + "%";
    return '<span>' + esc(item.label) + ' <b>' + esc(item.value) + '</b>'
      + '<em class="' + trend + '">' + changeText + '</em></span>';
  }).join("");

  el("tape").innerHTML = one + one;
}

/* ---------------------------------------------------------------- ゲージ */
function renderGauge(meta, reasons) {
  const ratio = Math.max(0, Math.min(1, meta.ratio || 0));

  el("gaugeNum").textContent = String(meta.scorePercent);
  el("gaugeArc").style.strokeDashoffset = String(308 * (1 - ratio));
  el("regimeName").textContent = meta.regime;
  el("regimeNote").textContent =
    "比較可能な " + meta.total + " 項目のうち "
    + meta.score + " 項目がリスクオン寄り";

  el("reasons").innerHTML = reasons.map((r) =>
    '<li class="' + (r.positive ? "on" : "off") + '">'
    + esc(r.text) + '</li>'
  ).join("");
}

/* ---------------------------------------------------------------- ストレス・リスク */
function renderStress(meta, riskMetrics) {
  el("stressText").textContent = meta.stress || "ストレス指標のデータが不足しています。";

  if (!riskMetrics.length) {
    el("riskMetrics").innerHTML = '<p class="empty">データがありません。</p>';
    return;
  }

  el("riskMetrics").innerHTML = riskMetrics.map((m) => {
    const vol = m.vol || "—";
    const mdd = m.mdd || "—";
    const sma = m.smaDev || "—";
    return '<div class="riskRow">'
      + '<strong>' + esc(m.label) + '</strong>'
      + '<div>'
      + '<span>年率ボラ ' + esc(vol) + '</span>'
      + '<span>最大DD ' + esc(mdd) + '</span>'
      + '<span>200観測線 ' + esc(sma) + '</span>'
      + '</div></div>';
  }).join("");
}

/* ---------------------------------------------------------------- スナップショット */
function sparkSvg(points) {
  if (!points || points.length < 2) return "";
  const w = 66, h = 16;
  const pts = points.map((v, i) =>
    (i / (points.length - 1) * w).toFixed(1) + ","
    + (h - v * (h - 2) - 1).toFixed(1)
  );
  const rising = points[points.length - 1] >= points[0];
  const color = rising ? "#34d399" : "#fb7185";
  return '<svg class="spark" viewBox="0 0 66 16" preserveAspectRatio="none" aria-hidden="true">'
    + '<polyline points="' + pts.join(" ") + '" fill="none"'
    + ' stroke="' + color + '" stroke-width="1.4"'
    + ' stroke-linejoin="round" stroke-linecap="round"/></svg>';
}

function chipClass(trend) {
  return trend === "up" ? "up" : trend === "down" ? "down" : "flat";
}

function signed(value, digits, suffix) {
  if (value === null || value === undefined) return "—";
  const sign = value > 0 ? "+" : "";
  return sign + Number(value).toFixed(digits) + (suffix || "");
}

function renderSnapshot(rows) {
  if (!rows.length) {
    el("snapshot").innerHTML = '<p class="empty">データがありません。</p>';
    return;
  }

  el("snapshot").innerHTML = rows.map((r) => {
    const cls = chipClass(r.trend);
    return '<div class="mrow" title="最終観測日 ' + esc(r.date) + '">'
      + '<div class="nm">' + esc(r.label) + '</div>'
      + '<div class="vl">' + esc(r.value) + '</div>'
      + '<div class="rt">' + sparkSvg(r.spark)
      + '<span class="chip ' + cls + '">' + signed(r.change, 2, "%") + '</span>'
      + '<span class="mdate">' + esc(r.date) + '</span></div></div>';
  }).join("");
}

/* ---------------------------------------------------------------- ヒート表 */
function heatColor(value) {
  if (value === null || value === undefined) return "";
  const alpha = 0.10 + Math.min(Math.abs(value) / 25, 1) * 0.55;
  const rgb = value >= 0 ? "52,211,153" : "251,113,133";
  return ' style="background:rgba(' + rgb + ',' + alpha.toFixed(2) + ')"';
}

function renderHeat(heat) {
  if (!heat.rows.length) {
    el("heat").innerHTML = '<p class="empty">表示できるデータがありません。</p>';
    return;
  }

  const head = heat.periods.map((p) => '<th>' + esc(p.label) + '</th>').join("")
    + '<th>全期間</th>';

  const body = heat.rows.map((row) => {
    const cells = row.values.map((v) => {
      if (v === null || v === undefined) return '<td class="na">—</td>';
      const cls = v >= 0 ? "pos" : "neg";
      return '<td class="h ' + cls + '"' + heatColor(v) + '>'
        + (v > 0 ? "+" : "") + Number(v).toFixed(1) + '</td>';
    }).join("");

    return '<tr><td title="最終観測日 ' + esc(row.date) + '">'
      + esc(row.label) + '</td><td>' + esc(row.last) + '</td>'
      + cells + '</tr>';
  }).join("");

  el("heat").innerHTML = '<div class="tableScroll"><table class="heat">'
    + '<thead><tr><th>指標</th><th>直近値</th>' + head + '</tr></thead>'
    + '<tbody>' + body + '</tbody></table></div>';
}

/* ---------------------------------------------------------------- ステータス */
function renderStatus(status) {
  el("statusSummary").textContent = status.summary;
  el("status").innerHTML = status.items.map((s) =>
    '<div class="sitem" title="' + esc(s.title) + '">'
    + '<span class="dot ' + (s.ok ? "ok" : "ng") + '"></span>'
    + '<span>' + esc(s.label) + '</span></div>'
  ).join("") || '<div class="sitem"><span class="dot ng"></span><span>記録なし</span></div>';
}

/* ---------------------------------------------------------------- タブ */
function renderPlotContainers(groups) {
  const shell = el("chartShell");
  const error = el("chartError");

  shell.querySelectorAll(".plot").forEach((plot) => plot.remove());

  groups.forEach((group, i) => {
    const plot = document.createElement("div");
    plot.id = "chart" + i;
    plot.className = "plot";
    plot.setAttribute("role", "tabpanel");
    plot.hidden = true;

    if (group.is_flowworld) {
      plot.classList.add("flowWorldPlot");

      const map = document.createElement("div");
      map.id = "fwMap" + i;
      map.className = "fwMap";

      const bottom = document.createElement("div");
      bottom.className = "fwBottom";

      const time = document.createElement("div");
      time.id = "fwTime" + i;
      time.className = "fwTime";

      const wheel = document.createElement("div");
      wheel.id = "fwWheel" + i;
      wheel.className = "fwWheel";

      bottom.append(time, wheel);
      plot.append(map, bottom);
    }

    shell.insertBefore(plot, error);
  });
}

function renderTabs(groups) {
  renderPlotContainers(groups);

  el("tabs").innerHTML = groups.map((g, i) =>
    '<button class="tab' + (i === 0 ? " active" : "") + '" data-i="' + i + '"'
    + ' type="button" role="tab" aria-selected="' + (i === 0 ? "true" : "false") + '"'
    + ' tabindex="' + (i === 0 ? "0" : "-1") + '">'
    + esc(g.label) + '</button>'
  ).join("");

  el("tabs").querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      setAuto(false);
      showTab(Number(btn.dataset.i));
    });
  });

  el("periods").querySelectorAll(".pbtn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      state.period = btn.dataset.p;
      el("periods").querySelectorAll(".pbtn").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      try { await applyPeriod(state.tab); }
      catch (e) { console.error("Period update failed:", e); }
    });
  });
}

/* ---------------------------------------------------------------- Plotly共通 */
function baseLayout(el, title) {
  const size = dimensions(el);
  return {
    autosize: true,
    width: size.width,
    height: size.height,
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: FONT, size: 10, color: "#a8b7cd" },
    margin: { l: 12, r: 12, t: title ? 34 : 18, b: 20 },
    title: title ? {
      text: title, x: 0.03, xanchor: "left",
      font: { family: FONT, size: 11, color: "#a8b7cd" }
    } : undefined,
    hoverlabel: {
      bgcolor: "#09101c",
      bordercolor: "rgba(94,234,212,.4)",
      font: { family: FONT, size: 11, color: "#e9eefa" }
    }
  };
}

function emptyLayout(el, title, message) {
  const layout = baseLayout(el, title);
  layout.xaxis = { visible: false };
  layout.yaxis = { visible: false };
  layout.annotations = [{
    text: message, x: 0.5, y: 0.5,
    xref: "paper", yref: "paper",
    showarrow: false,
    font: { family: FONT, size: 12, color: "#6f819a" }
  }];
  return layout;
}

/* ---------------------------------------------------------------- 折れ線 */
function tracesFor(group) {
  return (group.traces || []).map(function(trace) {
    const out = {
      type: "scatter",
      mode: trace.markers ? "lines+markers" : "lines",
      name: trace.name,
      x: trace.dates,
      y: trace.values,
      yaxis: trace.axis || "y",
      line: {
        color: trace.color,
        width: trace.width || 2,
        dash: trace.dash || "solid"
      },
      hovertemplate:
        "%{y:,.2f}" + (trace.unit || "") + "<extra>%{fullData.name}</extra>"
    };
    if (trace.markers) {
      out.marker = { size: 4, color: trace.color };
    }
    if (trace.fill) {
      out.fill = "tozeroy";
      out.fillcolor = "rgba(52,211,153,.10)";
    }
    return out;
  });
}

function layoutFor(group, el) {
  if (!(group.traces || []).length) {
    return emptyLayout(el, "", "このタブのデータを取得できませんでした");
  }

  const layout = baseLayout(el, "");
  layout.margin = { l: 48, r: group.y2 ? 54 : 20, t: 76, b: 42 };
  layout.hovermode = "x unified";
  layout.dragmode = "pan";
  layout.showlegend = true;
  layout.legend = {
    orientation: "h", x: 0, y: 1.02,
    xanchor: "left", yanchor: "bottom",
    font: { size: 9, color: "#a8b7cd" },
    bgcolor: "rgba(0,0,0,0)"
  };
  layout.xaxis = {
    type: "date",
    gridcolor: "rgba(148,163,184,.09)",
    zeroline: false,
    automargin: true,
    tickfont: { size: 9, color: "#6f819a" },
    showspikes: true,
    spikemode: "across",
    spikethickness: 1,
    spikedash: "dot",
    spikecolor: "rgba(94,234,212,.45)"
  };
  layout.yaxis = {
    gridcolor: "rgba(148,163,184,.09)",
    zeroline: false,
    automargin: true,
    tickfont: { size: 9, color: "#6f819a" },
    title: {
      text: group.y1 || "",
      font: { size: 10, color: "#6f819a" }
    }
  };
  if (group.y2) {
    layout.yaxis2 = {
      overlaying: "y", side: "right",
      showgrid: false, zeroline: false,
      automargin: true,
      tickfont: { size: 9, color: "#6f819a" },
      title: {
        text: group.y2 || "",
        font: { size: 10, color: "#6f819a" }
      }
    };
  }
  if (group.hline !== null && group.hline !== undefined) {
    layout.shapes = [{
      type: "line", xref: "paper", x0: 0, x1: 1,
      y0: group.hline, y1: group.hline,
      line: { color: "rgba(148,163,184,.35)", width: 1, dash: "dot" }
    }];
  }
  return layout;
}

async function renderChart(i) {
  const group = state.data.groups[i];
  const element = el("chart" + i);
  await Plotly.newPlot(element, tracesFor(group), layoutFor(group, element), CONFIG);
}

/* ---------------------------------------------------------------- フロー */
async function renderFlowWorld(i) {
  const flow = state.data.flow || {};
  const tasks = [];

  const mapEl = el("fwMap" + i);
  const timeEl = el("fwTime" + i);
  const wheelEl = el("fwWheel" + i);

  if (!mapEl || !timeEl || !wheelEl) {
    throw new Error("マネーフロー描画領域が見つかりません");
  }

  // サンキー
  {
    const links = (flow.sankey?.links || []).filter((link) =>
      Number.isFinite(link.value) && link.value > 0
    );

    if (!links.length) {
      tasks.push(Plotly.newPlot(
        mapEl, [],
        emptyLayout(mapEl, "上昇・下落モメンタム → 資産クラス → 地域",
          "比較可能な1ヶ月データがないか、価格変化がゼロです"),
        CONFIG
      ));
    } else {
      const colors = flow.sankey?.node_colors || [];
      const layout = baseLayout(mapEl, "マクロ源泉 → 資産クラス → 地域（概念モデル）");
      layout.margin = { l: 18, r: 18, t: 40, b: 18 };
      layout.font.size = 10;

      const sankeyData = [{
        type: "sankey",
        orientation: "h",
        arrangement: "snap",
        node: {
          pad: 12, thickness: 15,
          label: flow.sankey?.nodes || [],
          color: colors,
          line: { color: "rgba(148,163,184,.25)", width: 0.5 },
          hovertemplate: "%{label}<br>モデル強度: %{value:.3f}<extra></extra>"
        },
        link: {
          source: links.map((link) => link.source),
          target: links.map((link) => link.target),
          value: links.map((link) => link.value),
          color: links.map((link) => link.color
            || hexToRgba(colors[link.source] || "#38bdf8", 0.3)),
          hovertemplate:
            "%{source.label} → %{target.label}"
            + "<br>モデル強度: %{value:.3f}<extra></extra>"
        }
      }];

      tasks.push(Plotly.newPlot(mapEl, sankeyData, layout, CONFIG));
    }
  }

  // ヒートマップ
  {
    const rows = flow.matrix || [];
    const regions = flow.regions || [];
    const classes = flow.classes || [];
    const lookup = new Map();

    rows.forEach((row, ri) => {
      row.forEach((cell, ci) => {
        lookup.set(regions[ri] + "\u0000" + classes[ci], cell);
      });
    });

    const z = [];
    const customdata = [];
    let hasData = false;

    regions.forEach((region) => {
      const zrow = [];
      const customrow = [];

      classes.forEach((assetClass) => {
        const cell = lookup.get(region + "\u0000" + assetClass);
        const score = cell ? cell.score : null;
        zrow.push(score);
        if (score !== null && score !== undefined) hasData = true;
        customrow.push([
          cell && cell.ret !== null ? Number(cell.ret).toFixed(2) + "%" : "—",
          cell ? cell.count : 0
        ]);
      });

      z.push(zrow);
      customdata.push(customrow);
    });

    if (!hasData) {
      tasks.push(Plotly.newPlot(
        timeEl, [],
        emptyLayout(timeEl, "地域×資産クラス／1ヶ月モメンタム",
          "比較可能なデータがありません"),
        CONFIG
      ));
    } else {
      const layout = baseLayout(timeEl, "地域×資産クラス／1ヶ月モメンタム");
      layout.margin = { l: 66, r: 12, t: 38, b: 42 };
      layout.xaxis = { showgrid: false, automargin: true, tickfont: { size: 9 } };
      layout.yaxis = {
        showgrid: false, autorange: "reversed",
        automargin: true, tickfont: { size: 9 }
      };

      const heatData = [{
        type: "heatmap",
        x: classes,
        y: regions,
        z: z,
        customdata: customdata,
        zmin: -1, zmax: 1, zmid: 0,
        colorscale: [
          [0, "#be123c"],
          [0.5, "#182438"],
          [1, "#10b981"]
        ],
        showscale: false,
        hoverongaps: false,
        xgap: 2, ygap: 2,
        hovertemplate:
          "%{y} × %{x}"
          + "<br>平均スコア: %{z:.3f}"
          + "<br>平均1ヶ月リターン: %{customdata[0]}"
          + "<br>対象系列数: %{customdata[1]}"
          + "<extra></extra>"
      }];

      tasks.push(Plotly.newPlot(timeEl, heatData, layout, CONFIG));
    }
  }

  // ドーナツ
  {
    const rotation = flow.rotation || {};
    const values = rotation.values || [];
    const total = values.reduce((a, b) => a + b, 0);

    if (total <= 0) {
      tasks.push(Plotly.newPlot(
        wheelEl, [],
        emptyLayout(wheelEl, "正のモメンタム強度比",
          "正の平均モメンタムがありません"),
        CONFIG
      ));
    } else {
      const layout = baseLayout(wheelEl, "正のモメンタム強度比");
      layout.margin = { l: 8, r: 8, t: 38, b: 52 };
      layout.showlegend = true;
      layout.legend = {
        orientation: "h", x: 0.5, xanchor: "center",
        y: -0.03, yanchor: "top",
        font: { size: 9 }
      };
      layout.annotations = [{
        text: "正の<br>強度比", x: 0.5, y: 0.5,
        xref: "paper", yref: "paper",
        showarrow: false,
        font: { family: FONT, size: 11, color: "#a8b7cd" }
      }];

      const pieData = [{
        type: "pie",
        labels: rotation.labels || [],
        values: values,
        hole: 0.58,
        sort: false,
        direction: "clockwise",
        marker: {
          colors: rotation.colors || [],
          line: { color: "#0b1220", width: 1 }
        },
        textinfo: "percent",
        textposition: "inside",
        textfont: { family: FONT, size: 10, color: "#e9eefa" },
        hovertemplate:
          "%{label}<br>正の強度比: %{percent}"
          + "<br>平均正スコア: %{value:.3f}<extra></extra>"
      }];

      tasks.push(Plotly.newPlot(wheelEl, pieData, layout, CONFIG));
    }
  }

  await Promise.all(tasks);
}

/* ---------------------------------------------------------------- 描画管理 */
function ensureRendered(i) {
  if (state.rendered[i]) return Promise.resolve();
  if (state.jobs[i]) return state.jobs[i];

  state.jobs[i] = (async function() {
    try {
      if (state.data.groups[i].is_flowworld) {
        await renderFlowWorld(i);
      } else {
        await renderChart(i);
      }
      state.rendered[i] = true;
    } finally {
      delete state.jobs[i];
    }
  })();

  return state.jobs[i];
}

async function applyPeriod(i) {
  const group = state.data.groups[i];
  const element = el("chart" + i);

  if (!state.rendered[i] || group.is_flowworld
      || !(group.traces || []).length || i !== state.tab || element.hidden) {
    return;
  }

  if (state.period === "ALL") {
    await Plotly.relayout(element, { "xaxis.autorange": true });
    return;
  }

  const daysMap = { "1M": 30, "3M": 91, "6M": 182, "1Y": 365 };
  const days = daysMap[state.period];
  if (!days) return;

  const lastDates = group.traces
    .filter((t) => t.dates.length > 0)
    .map((t) => t.dates[t.dates.length - 1])
    .sort();

  if (!lastDates.length) return;

  const lastText = lastDates[lastDates.length - 1];
  const last = new Date(lastText + "T00:00:00Z");
  const start = new Date(last.getTime() - days * 86400000);

  await Plotly.relayout(element, {
    "xaxis.autorange": false,
    "xaxis.range": [start.toISOString().slice(0, 10), lastText]
  });
}

function activePlotElements() {
  if (!state.rendered[state.tab]) return [];
  const group = state.data.groups[state.tab];
  if (group.is_flowworld) {
    return ["fwMap", "fwTime", "fwWheel"]
      .map((prefix) => el(prefix + state.tab))
      .filter(Boolean);
  }
  const element = el("chart" + state.tab);
  return element ? [element] : [];
}

async function resizeActive() {
  if (!window.Plotly) return;
  const tasks = activePlotElements().map(async (element) => {
    if (!element._fullLayout || element.getClientRects().length === 0
        || element.clientWidth <= 0 || element.clientHeight <= 0) {
      return;
    }
    const size = dimensions(element);
    if (Math.abs(element._fullLayout.width - size.width) > 1
        || Math.abs(element._fullLayout.height - size.height) > 1) {
      await Plotly.relayout(element, {
        width: size.width,
        height: size.height
      });
    }
    if (element.getClientRects().length > 0
        && element.clientWidth > 0 && element.clientHeight > 0) {
      await Plotly.Plots.resize(element);
    }
  });
  await Promise.all(tasks);
}

function displayError(message) {
  el("chartError").textContent = message;
  el("chartError").hidden = false;
}

/* ---------------------------------------------------------------- タブ表示 */
async function showTab(index) {
  const groups = state.data.groups;
  if (!groups.length) return;

  const i = ((index % groups.length) + groups.length) % groups.length;
  const token = ++state.switchToken;
  state.tab = i;

  el("tabs").querySelectorAll(".tab").forEach((btn) => {
    const active = Number(btn.dataset.i) === i;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
    btn.tabIndex = active ? 0 : -1;
  });

  groups.forEach((_, k) => {
    const element = el("chart" + k);
    if (element) element.hidden = k !== i;
  });

  const group = groups[i];
  el("chartCaption").textContent = group.caption || "";

  el("periods").querySelectorAll(".pbtn").forEach((btn) => {
    btn.disabled = Boolean(group.is_flowworld);
    btn.title = group.is_flowworld
      ? "マネーフローは1ヶ月固定です"
      : "表示する日付範囲を変更します";
  });

  el("chartError").hidden = true;

  if (!window.Plotly) {
    displayError(
      "Plotly.jsを読み込めませんでした。"
      + "CDN版ではネットワーク接続を確認してください。"
      + "オフライン閲覧には --inline-plotlyjs を指定してください。"
    );
    return;
  }

  try {
    await nextPaint();
    if (token !== state.switchToken) return;

    const outer = el("chart" + i);
    if (!outer || outer.clientWidth <= 0 || outer.clientHeight <= 0) {
      throw new Error("描画領域の幅または高さが0です");
    }

    await ensureRendered(i);
    if (token !== state.switchToken) return;

    await applyPeriod(i);
    await nextPaint();
    if (token !== state.switchToken) return;

    await resizeActive();
  } catch (error) {
    console.error("Dashboard rendering failed:", error);
    if (token === state.switchToken) {
      displayError(
        "チャート描画に失敗しました: "
        + (error && error.message ? error.message : String(error))
      );
    }
  }
}

/* ---------------------------------------------------------------- 自動・全画面 */
function setAuto(enabled) {
  state.auto = Boolean(enabled);
  const btn = el("autoBtn");
  btn.classList.toggle("on", state.auto);
  btn.textContent = state.auto ? "AUTO" : "MANUAL";
  btn.setAttribute("aria-pressed", state.auto ? "true" : "false");
}

el("autoBtn").addEventListener("click", () => setAuto(!state.auto));

const chartPanel = document.querySelector(".chartPanel");
chartPanel.addEventListener("mouseenter", () => { state.hover = true; });
chartPanel.addEventListener("mouseleave", () => { state.hover = false; });

setInterval(() => {
  if (!state.auto || state.hover || document.hidden || !window.Plotly) return;
  showTab(state.tab + 1);
}, 9000);

async function toggleFullscreen() {
  try {
    if (!document.fullscreenElement) {
      if (document.documentElement.requestFullscreen) {
        await document.documentElement.requestFullscreen();
      }
    } else if (document.exitFullscreen) {
      await document.exitFullscreen();
    }
  } catch (error) {
    console.warn("Fullscreen unavailable:", error);
  }
}

el("fsBtn").addEventListener("click", () => toggleFullscreen());

document.addEventListener("keydown", (event) => {
  const target = event.target;
  if (target && (target.isContentEditable
      || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))) {
    return;
  }
  if (event.altKey || event.ctrlKey || event.metaKey) return;

  if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
    event.preventDefault();
    setAuto(false);
    showTab(state.tab + (event.key === "ArrowRight" ? 1 : -1));
  } else if (event.key === "f" || event.key === "F") {
    event.preventDefault();
    toggleFullscreen();
  }
});

/* ---------------------------------------------------------------- リサイズ */
let resizeTimer = null;
function scheduleResize() {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(async () => {
    try {
      await nextPaint();
      await resizeActive();
    } catch (error) {
      console.warn("Chart resize failed:", error);
    }
  }, 100);
}

window.addEventListener("resize", scheduleResize);
document.addEventListener("fullscreenchange", scheduleResize);

if ("ResizeObserver" in window) {
  const observer = new ResizeObserver(scheduleResize);
  observer.observe(el("chartShell"));
}

/* ---------------------------------------------------------------- ゲージアニメ */
const gaugeNum = el("gaugeNum");
const gaugeArc = el("gaugeArc");
const reducedMotion = window.matchMedia
  && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

if (gaugeNum) {
  const target = Number(gaugeNum.dataset.num || 0);
  if (reducedMotion) {
    gaugeNum.textContent = String(Math.round(target));
  } else {
    let started = null;
    function step(timestamp) {
      if (started === null) started = timestamp;
      const progress = Math.min((timestamp - started) / 820, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      gaugeNum.textContent = String(Math.round(target * eased));
      if (progress < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }
}

if (gaugeArc) {
  const ratio = Math.max(0, Math.min(1, Number(gaugeArc.dataset.ratio || 0)));
  setTimeout(() => {
    gaugeArc.style.strokeDashoffset = String(308 * (1 - ratio));
  }, 80);
}

/* ---------------------------------------------------------------- 起動 */
async function boot() {
  try {
    state.data = await loadData();
  } catch (error) {
    el("chartCaption").textContent = String(error.message || error);
    return;
  }

  const data = state.data;

  renderHeader(data.meta);
  renderTicker(data.ticker);
  renderGauge(data.meta, data.reasons);
  renderStress(data.meta, data.riskMetrics);
  renderSnapshot(data.snapshot);
  renderHeat(data.heat);
  renderStatus(data.status);
  renderTabs(data.groups);

  // ゲージデータ反映
  const ratio = Math.max(0, Math.min(1, data.meta.ratio || 0));
  el("gaugeArc").dataset.ratio = String(ratio);
  el("gaugeArc").style.strokeDashoffset = String(308 * (1 - ratio));
  el("gaugeNum").dataset.num = String(data.meta.scorePercent);
  el("gaugeNum").textContent = String(data.meta.scorePercent);

  showTab(0);
}

document.addEventListener("DOMContentLoaded", boot);
