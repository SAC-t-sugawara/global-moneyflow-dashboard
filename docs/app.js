/* Global Money Flow ── 描画層
 *
 * 入力は data/latest.json だけ（形は scripts/dash_payload.py が決める）。
 * グラフは Chart.js の1枚キャンバスを使い回すので、Plotly のような
 * 巨大な同梱物は不要。--inline で作る単体HTMLでもそのまま動く。
 */
"use strict";

const CHART_CDNS = [
  "https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js",
  "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.4/chart.umd.min.js",
];

const COLORS = {
  up: "#00e6a8",
  down: "#ff5470",
  ink: "#e9e9f0",
  ink2: "#a8b7cd",
  muted: "#6f819a",
  grid: "rgba(148,163,184,.12)",
};

const state = { data: null, tab: 0, period: 365, chart: null, flowChart: null };

/* ---------------------------------------------------------------- 読み込み */
async function loadData() {
  if (window.DASH_DATA) return window.DASH_DATA;

  const res = await fetch("data/latest.json", { cache: "no-store" });

  if (!res.ok) throw new Error("data/latest.json を読めませんでした");
  return res.json();
}

function loadScriptOnce(sources) {
  if (window.Chart) return Promise.resolve();

  return new Promise((resolve, reject) => {
    let index = 0;

    const tryNext = () => {
      if (index >= sources.length) {
        reject(new Error("Chart.js を読み込めませんでした"));
        return;
      }

      const el = document.createElement("script");
      el.src = sources[index++];
      el.onload = () => resolve();
      el.onerror = tryNext;
      document.head.appendChild(el);
    };

    tryNext();
  });
}

/* ---------------------------------------------------------------- 小物 */
const el = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => (
  { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]
));

function trendClass(trend) {
  return trend === "up" ? "up" : trend === "down" ? "down" : "flat";
}

function signed(value, digits = 2, suffix = "%") {
  if (value === null || value === undefined) return "—";
  const sign = value > 0 ? "+" : "";
  return sign + Number(value).toFixed(digits) + suffix;
}

function sparkSvg(points) {
  if (!points || points.length < 2) return "";

  const w = 66, h = 16;
  const pts = points.map((v, i) =>
    `${(i / (points.length - 1) * w).toFixed(1)},${(h - v * (h - 2) - 1).toFixed(1)}`
  );
  const rising = points[points.length - 1] >= points[0];

  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">
    <polyline points="${pts.join(" ")}" fill="none"
      stroke="${rising ? COLORS.up : COLORS.down}" stroke-width="1.4"
      stroke-linejoin="round" stroke-linecap="round"/></svg>`;
}

/* ---------------------------------------------------------------- ヘッダー */
function renderHeader(meta) {
  el("updatedAt").textContent = meta.updatedAt;
  el("periodText").textContent = "観測期間 " + meta.period;
  el("demoBadge").innerHTML = meta.demo
    ? '<span class="badge">DEMO</span>' : "";
  el("footSource").textContent = meta.demo
    ? "デモ数値：実際の市場データではありません"
    : "Yahoo Finance ／ FRED ／ DefiLlama";
}

/* ---------------------------------------------------------------- ティッカー */
function renderTicker(items) {
  if (!items.length) {
    el("tape").innerHTML = "<span>市場データを取得できませんでした</span>";
    return;
  }

  const one = items.map((item) => `
    <span>${esc(item.label)} <b>${esc(item.value)}</b>
      <em class="${trendClass(item.trend)}">${signed(item.change)}</em></span>
  `).join("");

  el("tape").innerHTML = one + one;
}

/* ---------------------------------------------------------------- ゲージ */
function renderGauge(meta, reasons) {
  const ratio = Math.max(0, Math.min(1, meta.ratio || 0));

  el("gaugeNum").textContent = String(meta.scorePercent);
  el("gaugeArc").style.strokeDashoffset = String(308 * (1 - ratio));
  el("regimeName").textContent = meta.regime;
  el("regimeNote").textContent = `比較可能な ${meta.total} 項目のうち `
    + `${meta.score} 項目がリスクオン寄り`;

  el("reasons").innerHTML = reasons.map((r) => `
    <li class="${r.positive ? "on" : "off"}">${esc(r.text)}</li>
  `).join("");
}

/* ---------------------------------------------------------------- KPI */
function renderKpis(cards) {
  el("kpis").innerHTML = cards.length ? cards.map((c) => `
    <div class="kpi">
      <div class="kpi-h">${esc(c.label)}</div>
      <div class="kpi-v">${esc(c.value)}</div>
      <div class="kpi-f"><span class="${trendClass(c.trend)}">${signed(c.change)}</span>
        ${sparkSvg(c.spark)}</div>
    </div>
  `).join("") : '<p class="empty">データがありません。</p>';
}

/* ---------------------------------------------------------------- スナップショット */
function renderSnapshot(rows) {
  el("snapshot").innerHTML = rows.length ? rows.map((r) => `
    <div class="mrow" title="最終観測日 ${esc(r.date)}">
      <div class="nm">${esc(r.label)}</div>
      <div class="vl">${esc(r.value)}</div>
      <div class="rt">${sparkSvg(r.spark)}
        <span class="chip ${trendClass(r.trend)}">${signed(r.change)}</span>
        <span class="mdate">${esc(r.date)}</span></div>
    </div>
  `).join("") : '<p class="empty">データがありません。</p>';
}

/* ---------------------------------------------------------------- ヒート表 */
function heatColor(value) {
  if (value === null || value === undefined) return "";

  const alpha = 0.10 + Math.min(Math.abs(value) / 25, 1) * 0.55;
  const rgb = value >= 0 ? "0,230,168" : "255,84,112";
  return `background:rgba(${rgb},${alpha.toFixed(2)})`;
}

function renderHeat(heat) {
  const head = heat.periods.map((p) => `<th>${esc(p.label)}</th>`).join("");

  const body = heat.rows.map((row) => {
    const cells = row.values.map((v) => (
      v === null || v === undefined
        ? '<td class="na">—</td>'
        : `<td style="${heatColor(v)}">${v > 0 ? "+" : ""}${v.toFixed(1)}</td>`
    )).join("");

    return `<tr><td title="最終観測日 ${esc(row.date)}">${esc(row.label)}</td>
      <td>${esc(row.last)}</td>${cells}</tr>`;
  }).join("");

  el("heat").innerHTML = heat.rows.length
    ? `<div class="tableScroll"><table class="heat">
        <thead><tr><th>指標</th><th>直近値</th>${head}<th>全期間</th></tr></thead>
        <tbody>${body}</tbody></table></div>`
    : '<p class="empty">表示できるデータがありません。</p>';
}

/* ---------------------------------------------------------------- ステータス */
function renderStatus(status) {
  el("statusSummary").textContent = status.summary;
  el("status").innerHTML = status.items.map((s) => `
    <div class="sitem" title="${esc(s.title)}">
      <span class="dot ${s.ok ? "ok" : "ng"}"></span><span>${esc(s.label)}</span>
    </div>`).join("") || '<div class="sitem"><span class="dot ng"></span><span>記録なし</span></div>';
}

/* ---------------------------------------------------------------- タブ */
function renderTabs(groups) {
  el("tabs").innerHTML = groups.map((g, i) => `
    <button class="tab${i === 0 ? " active" : ""}" data-i="${i}"
      type="button" role="tab">${esc(g.label)}</button>
  `).join("");

  el("tabs").querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => showTab(Number(btn.dataset.i)));
  });

  el("periods").querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.period = btn.dataset.days === "all" ? null : Number(btn.dataset.days);
      el("periods").querySelectorAll("button").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      drawChart();
    });
  });
}

function showTab(index) {
  const groups = state.data.groups;
  state.tab = ((index % groups.length) + groups.length) % groups.length;

  el("tabs").querySelectorAll(".tab").forEach((btn) => {
    btn.classList.toggle("active", Number(btn.dataset.i) === state.tab);
  });

  const group = groups[state.tab];
  el("chartCaption").textContent = group.caption || "";
  el("normalChart").hidden = Boolean(group.is_flowworld);
  el("flowChart").hidden = !group.is_flowworld;
  el("periodWrap").style.visibility = group.is_flowworld ? "hidden" : "visible";

  if (group.is_flowworld) {
    // hidden解除後、レイアウト確定を待ってから描画
    requestAnimationFrame(() => requestAnimationFrame(drawFlow));
  } else {
    drawChart();
  }
}

/* ---------------------------------------------------------------- 折れ線 */
function alignSeries(traces) {
  const labels = Array.from(new Set(
    traces.flatMap((t) => t.dates)
  )).sort();

  const position = new Map(labels.map((d, i) => [d, i]));

  const datasets = traces.map((t) => {
    const data = new Array(labels.length).fill(null);

    t.dates.forEach((d, i) => { data[position.get(d)] = t.values[i]; });

    return {
      label: t.name,
      data,
      yAxisID: t.axis === "y2" ? "y2" : "y",
      borderColor: t.color,
      backgroundColor: t.color,
      borderWidth: t.width || 1.6,
      borderDash: t.dash === "dash" ? [5, 4]
        : t.dash === "dot" ? [2, 3] : [],
      pointRadius: 0,
      pointHitRadius: 8,
      tension: 0.22,
      spanGaps: true,
      unit: t.unit || "",
    };
  });

  return { labels, datasets };
}

function drawChart() {
  const group = state.data.groups[state.tab];

  if (!group || group.is_flowworld) return;

  if (state.chart) { state.chart.destroy(); state.chart = null; }

  if (!group.traces.length) {
    el("chartEmpty").hidden = false;
    el("normalChart").style.display = "none";
    return;
  }

  el("chartEmpty").hidden = true;
  el("normalChart").style.display = "block";

  const { labels, datasets } = alignSeries(group.traces);

  let start = 0;

  if (state.period && labels.length > 1) {
    const last = new Date(labels[labels.length - 1] + "T00:00:00Z").getTime();
    const limit = last - state.period * 86400000;
    start = labels.findIndex((d) => new Date(d + "T00:00:00Z").getTime() >= limit);
    if (start < 0) start = 0;
  }

  const shown = {
    labels: labels.slice(start),
    datasets: datasets.map((d) => ({ ...d, data: d.data.slice(start) })),
  };

  const hasAxis2 = datasets.some((d) => d.yAxisID === "y2");

  state.chart = new Chart(el("normalChart"), {
    type: "line",
    data: shown,
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 260 },
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          labels: {
            color: COLORS.ink2, boxWidth: 10, boxHeight: 10,
            font: { size: 10 }, usePointStyle: true,
          },
        },
        tooltip: {
          backgroundColor: "#0b1020",
          borderColor: "rgba(0,240,255,.35)",
          borderWidth: 1,
          titleColor: COLORS.ink,
          bodyColor: COLORS.ink2,
          callbacks: {
            label: (ctx) => ` ${ctx.dataset.label}: `
              + Number(ctx.parsed.y).toLocaleString("ja-JP",
                  { maximumFractionDigits: 2 })
              + (ctx.dataset.unit || ""),
          },
        },
      },
      scales: {
        x: {
          grid: { color: COLORS.grid },
          ticks: { color: COLORS.muted, font: { size: 9 }, maxTicksLimit: 8 },
        },
        y: {
          position: "left",
          grid: { color: COLORS.grid },
          ticks: { color: COLORS.muted, font: { size: 9 } },
          title: {
            display: Boolean(group.y1), text: group.y1,
            color: COLORS.muted, font: { size: 10 },
          },
        },
        y2: hasAxis2 ? {
          position: "right",
          grid: { display: false },
          ticks: { color: COLORS.muted, font: { size: 9 } },
          title: {
            display: true, text: group.y2 || "",
            color: COLORS.muted, font: { size: 10 },
          },
        } : undefined,
      },
    },
  });
}

/* ---------------------------------------------------------------- フロー */
function drawFlow() {
  const flow = state.data.flow;

  /* canvasサイズチェック：親の高さが0なら少し後で再試行 */
  const wheelBox = el("flowWheel").parentElement;
  if (wheelBox.clientHeight === 0) {
    setTimeout(drawFlow, 60);
    return;
  }

  /* 資産クラスの平均スコア（横棒） */
  const bars = flow.classes.map((name, i) => {
    const score = flow.classScores[i] ?? 0;
    const width = Math.min(Math.abs(score) * 100, 100);
    const color = score >= 0 ? COLORS.up : COLORS.down;

    return `<div class="fbar">
      <span>${esc(name)}</span>
      <span class="t"><i style="width:${width}%;background:${color}"></i></span>
      <span class="v">${score >= 0 ? "+" : ""}${score.toFixed(2)}</span>
    </div>`;
  }).join("");

  const upDown = flow.upDown || { up: 0, down: 0 };
  const total = upDown.up + upDown.down || 1;

  el("flowBars").innerHTML = `
    <div class="fbar">
      <span>上昇</span>
      <span class="t"><i style="width:${(upDown.up / total * 100).toFixed(0)}%;
        background:${COLORS.up}"></i></span>
      <span class="v">${upDown.up.toFixed(2)}</span>
    </div>
    <div class="fbar">
      <span>下落</span>
      <span class="t"><i style="width:${(upDown.down / total * 100).toFixed(0)}%;
        background:${COLORS.down}"></i></span>
      <span class="v">${upDown.down.toFixed(2)}</span>
    </div>
    <div class="ph" style="margin:12px 0 2px">資産クラス別の平均モメンタム</div>
    ${bars}`;

  /* 地域 × 資産クラス */
  const head = flow.classes.map((c) => `<th>${esc(c)}</th>`).join("");
  const rows = flow.regions.map((region, ri) => {
    const cells = flow.matrix[ri].map((cell) => {
      if (cell.score === null) return '<td class="na">—</td>';

      const alpha = 0.10 + Math.min(Math.abs(cell.score), 1) * 0.6;
      const rgb = cell.score >= 0 ? "0,230,168" : "255,84,112";

      return `<td style="background:rgba(${rgb},${alpha.toFixed(2)})"
        title="平均1ヶ月リターン ${signed(cell.ret)}／${cell.count}系列">
        ${cell.score >= 0 ? "+" : ""}${cell.score.toFixed(2)}</td>`;
    }).join("");

    return `<tr><th>${esc(region)}</th>${cells}</tr>`;
  }).join("");

  el("flowMatrix").innerHTML = `<table class="matrix">
    <thead><tr><th></th>${head}</tr></thead><tbody>${rows}</tbody></table>`;

  /* ドーナツ */
  if (state.flowChart) { state.flowChart.destroy(); state.flowChart = null; }

  const values = flow.rotation.values;
  const sum = values.reduce((a, b) => a + b, 0);

  if (sum <= 0) {
    el("flowWheelEmpty").hidden = false;
    return;
  }

  el("flowWheelEmpty").hidden = true;

  state.flowChart = new Chart(el("flowWheel"), {
    type: "doughnut",
    data: {
      labels: flow.rotation.labels,
      datasets: [{
        data: values,
        backgroundColor: flow.classColors,
        borderColor: "#0b1020",
        borderWidth: 1,
        hoverOffset: 4,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "58%",
      plugins: {
        legend: {
          position: "bottom",
          labels: { color: COLORS.ink2, boxWidth: 9, font: { size: 9 } },
        },
        tooltip: {
          backgroundColor: "#0b1020",
          callbacks: {
            label: (ctx) => ` ${ctx.label}: `
              + (ctx.parsed / sum * 100).toFixed(1) + "%",
          },
        },
      },
    },
  });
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
  renderKpis(data.kpis);
  renderSnapshot(data.snapshot);
  renderHeat(data.heat);
  renderStatus(data.status);
  renderTabs(data.groups);

  try {
    await loadScriptOnce(CHART_CDNS);
  } catch (error) {
    el("chartCaption").textContent =
      "Chart.js を読み込めませんでした（オフライン時は --inline で生成してください）";
    return;
  }

  showTab(0);
}

document.addEventListener("keydown", (event) => {
  if (!state.data) return;
  if (event.key === "ArrowRight") showTab(state.tab + 1);
  if (event.key === "ArrowLeft") showTab(state.tab - 1);
});

document.addEventListener("DOMContentLoaded", boot);
