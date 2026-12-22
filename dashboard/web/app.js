"use strict";

// Same-origin JSON only. Escape every data value before inserting it as HTML.
const $ = selector => document.querySelector(selector);
const view = $("#view");
const controls = $("#controls");
const source = $("#source");
const esc = value => String(value ?? "").replace(/[&<>"']/g, ch =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]);
const nameOf = value => esc(value).replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
const n = (value, digits = 0) => value == null ? "–" :
  value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const money = (value, digits = 0) => value == null ? "–" : "R$" + n(value, digits);
const pct = value => value == null ? "–" : n(value, 1) + "%";
const compact = value => value.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });
const dateText = (date, options = { day: "numeric", month: "short", year: "numeric" }) =>
  new Date(date + "T00:00:00Z").toLocaleDateString("en-GB", { ...options, timeZone: "UTC" });
const amount = (rows, key) => rows.reduce((a, row) => a + (row[key] ?? 0), 0);
const shortID = id => id.length > 16 ? esc(id.slice(0, 8) + "…" + id.slice(-4)) : esc(id);
const skuLink = id => `<a href="#forecast/${esc(encodeURIComponent(id))}" title="${esc(id)}"><code>${shortID(id)}</code></a>`;
const paths = {
  overview: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  products: "m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5",
  forecast: "M3 3v18h18M6 15l5-6 4 3 6-7M16 5h5v5",
  inventory: "M3 4h18v5H3zM5 9v12h14V9M10 13h4",
  suppliers: "M2 5h12v12H8M5 17H2V5M14 9h4l4 5v3h-2M14 17h2M8 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0M20 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  orders: "M4 7h16l1 14H3L4 7zM8 9V6a4 4 0 0 1 8 0v3",
  cash: "M2 5h20v14H2zM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0M5 12h.2M19 12h.2",
  download: "M12 3v11m-5-5 5 5 5-5M4 15v5h16v-5",
  search: "M17 10a7 7 0 1 0-14 0 7 7 0 1 0 14 0m-2 5 6 6",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2"
};
const icon = key => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[key]}"/></svg>`;
const screens = {
  overview: ["Overview", "Executive overview", overview],
  products: ["Products", "Product analytics", products],
  forecast: ["Forecast", "Demand forecast", forecast],
  inventory: ["Inventory", "Inventory intelligence", inventory],
  suppliers: ["Suppliers", "Supplier performance", suppliers]
};
const colors = ["#007f70", "#506ace", "#c3781e", "#c55461"];
const pageSize = 12;
let current, state, pending, sequence = 0, observers = [];

async function get(path, params = {}) {
  const request = pending;
  const url = path + "?" + new URLSearchParams(params);
  let result;
  if (offline) {
    result = offline[url];
    if (!result) throw new Error("This query is outside the saved sample. Use the local API for all rows.");
  } else {
    const response = await fetch(url, { signal: request.signal });
    result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Invalid query. Check your filters.");
  }
  if (request.signal.aborted) throw new DOMException("Aborted", "AbortError");
  const { as_of, source: origin } = result.meta;
  const simulation = current === "suppliers" || current === "inventory";
  $("#credit").innerHTML = origin === "olist" ?
    'Adapted from <a href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce" target="_blank" rel="noopener">Olist</a> · <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noopener">CC BY-NC-SA 4.0</a>' : "";
  source.innerHTML = (origin === "demo" ? '<span class="tag warn">Synthetic demo</span>' :
    '<span class="tag">Olist sales</span>') +
    (simulation ? '<span class="tag warn">Simulated planning</span>' : "") +
    `<span>Through ${dateText(as_of)}</span>`;
  return result;
}

function route() {
  const [page, id] = location.hash.slice(1).split("/");
  current = Object.hasOwn(screens, page) ? page : "overview";
  state = { offset: 0, sort: "top", q: "", status: "", grain: "month", metric: "revenue", split: "test" };
  if (id && current === "forecast") {
    try { state.sku = decodeURIComponent(id); } catch { state.sku = ""; }
  }
  $("nav").innerHTML = Object.entries(screens).map(([key, screen]) =>
    `<a href="#${key}" ${key === current ? 'aria-current="page"' : ""}>${icon(key)}${screen[0]}</a>`).join("");
  document.title = screens[current][1] + " | SupplyChainIQ";
  $("h1").textContent = screens[current][1];
  window.scrollTo(0, 0);
  render();
}

async function render() {
  const token = ++sequence;
  pending?.abort();
  pending = new AbortController();
  observers.forEach(o => o.disconnect());
  observers = [];
  controls.replaceChildren();
  view.setAttribute("aria-busy", "true");
  view.innerHTML = '<div class="notice">Loading metrics…</div>';
  try {
    await screens[current][2]();
  } catch (error) {
    if (token !== sequence || error.name === "AbortError") return;
    source.textContent = "Data unavailable";
    view.innerHTML = `<div class="notice"><h2>Could not load this view</h2><p>${esc(error.message)}</p>
      <div class="row"><button id="retry">Try again</button><a href="#products">Browse products</a></div></div>`;
    $("#retry").onclick = render;
  } finally {
    if (token === sequence) view.setAttribute("aria-busy", "false");
  }
}

function select(key, label, options, value = state[key], target = controls) {
  const input = document.createElement("select");
  input.setAttribute("aria-label", label);
  for (const [k, title] of Object.entries(options)) input.add(new Option(title, k));
  input.value = value;
  input.onchange = () => { state[key] = input.value; state.offset = 0; render(); };
  target.append(input);
}

function search() {
  const form = document.createElement("form");
  form.className = "row";
  form.innerHTML = `<input type="search" aria-label="Product ID or category" maxlength="100" placeholder="ID or category" value="${esc(state.q)}">
    <button aria-label="Search">${icon("search")}</button>`;
  form.onsubmit = event => {
    event.preventDefault();
    state.q = form.querySelector("input").value.trim();
    state.offset = 0;
    render();
  };
  controls.append(form);
}

function download(rows, label, meta) {
  if (!rows.length) return;
  const button = document.createElement("button");
  button.className = "dark";
  button.innerHTML = icon("download") + label;
  button.onclick = () => {
    const safe = cell => {
      let text = String(cell ?? "");
      if (typeof cell === "string" && /^\s*[=+@-]/.test(cell)) text = "'" + text;
      return '"' + text.replaceAll('"', '""') + '"';
    };
    const fields = Object.keys(rows[0]);
    const records = [["source", "as_of", ...fields], ...rows.map(row =>
      [meta.source, meta.as_of, ...fields.map(field => row[field])])];
    const csv = records.map(row => row.map(safe).join(",")).join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
    a.download = `${current}-${meta.source}-${meta.as_of}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  };
  controls.append(button);
}

function metrics(rows) {
  return `<div class="stats">${rows.map(([label, value, caption, glyph]) =>
    `<div class="metric"><span class="badge">${icon(glyph)}</span><h3>${label}</h3>
      <strong class="value ${String(value).length > 9 ? "long" : ""}">${value}</strong>
      <small>${caption}</small></div>`).join("")}</div>`;
}

function panel(title, caption, body, extra = "") {
  return `<section><div class="panel-title"><div><h2>${title}</h2><p class="muted">${caption}</p></div>${extra}</div>${body}</section>`;
}

function rank(rows, key, measure, format = n) {
  const max = Math.max(0, ...rows.map(r => r[measure]));
  return `<div class="rank">${rows.map(row => `<div><div class="label">
      <span title="${esc(row[key])}">${nameOf(row[key])}</span><strong>${format(row[measure])}</strong></div>
      <div class="track"><span style="width:${max ? 100 * row[measure] / max : 0}%"></span></div></div>`).join("")}</div>`;
}

function table(headers, rows, left = 1) {
  if (!rows.length) return '<p class="muted">No matching records.</p>';
  const cells = (row, tag) => row.map((cell, i) => `<${tag} class="${i < left ? "left" : ""}">${cell}</${tag}>`).join("");
  return `<div class="table-box" tabindex="0"><table><thead><tr>${cells(headers, "th")}</tr></thead>
    <tbody>${rows.map(row => `<tr>${cells(row, "td")}</tr>`).join("")}</tbody></table></div>`;
}

function pager({ total, offset, limit, items }) {
  const nav = document.createElement("div");
  nav.className = "pager";
  nav.innerHTML = `<span>${items.length ? n(offset + 1) + "–" + n(offset + items.length) : "0"} of ${n(total)}</span>
    <div class="row"><button ${offset ? "" : "disabled"}>Previous</button>
    <button ${offset + limit >= total ? "disabled" : ""}>Next</button></div>`;
  if (offline) {
    nav.querySelector(".row").remove();
    nav.firstElementChild.textContent += " · Saved sample";
  }
  nav.querySelectorAll("button").forEach((button, i) => {
    button.onclick = () => { state.offset += (i ? limit : -limit); render(); };
  });
  $("#paged").append(nav);
}

// Responsive SVG with keyboard and pointer access to exact values.
function chart(id, rows, series, format, monthly = false) {
  const el = $("#" + id);
  if (!rows.length) {
    el.innerHTML = '<span class="muted">No observations in this period.</span>';
    return;
  }
  const label = date => dateText(date, monthly ? { month: "short", year: "numeric" } : { month: "short", day: "numeric" });
  const max = Math.max(1, ...rows.flatMap(row => series.map(([key]) => row[key] || 0)));
  const unit = 10 ** Math.floor(Math.log10(max / 4));
  const top = 4 * Math.ceil(max / (4 * unit)) * unit;
  function draw() {
    const w = el.clientWidth, h = el.clientHeight, pad = 46, end = w - 25;
    if (w < 100) return;
    const x = i => rows.length === 1 ? (pad + end) / 2 : pad + (end - pad) * i / (rows.length - 1);
    const y = value => h - 30 - (h - 44) * value / top;
    let svg = `<defs><linearGradient id="area-${id}" x1="0" x2="0" y1="0" y2="1">
      <stop stop-color="#20ad95" stop-opacity=".24"/><stop offset="100%" stop-color="#20ad95" stop-opacity=".015"/>
      </linearGradient></defs>`;
    for (let i = 0; i <= 4; i++) {
      const v = top * i / 4;
      svg += `<path d="M${pad} ${y(v)}H${end}" stroke="#e4ebee" stroke-dasharray="4 3"/>
        <text x="${pad - 10}" y="${y(v) + 4}" text-anchor="end">${compact(v)}</text>`;
    }
    const labels = Math.min(rows.length, Math.max(2, Math.floor((end - pad) / 74) + 1));
    for (let i = 0; i < labels; i++) {
      const index = Math.round(i * (rows.length - 1) / Math.max(1, labels - 1));
      svg += `<text x="${x(index)}" y="${h - 5}" text-anchor="middle">${label(rows[index].day)}</text>`;
    }
    series.forEach(([key], j) => {
      // Break the line across empty calendar periods. Never imply a recorded zero.
      const segments = [];
      rows.forEach((row, i) => {
        if (row[key] == null) return;
        if (rows[i - 1]?.[key] == null) segments.push([]);
        segments.at(-1).push([x(i), y(row[key])]);
      });
      for (const coords of segments) {
        const path = "M" + coords.map(pair => pair.join(" ")).join(" L");
        if (!j) svg += `<path fill="url(#area-${id})" d="${path}V${y(0)}H${coords[0][0]}Z"/>`;
        svg += `<path d="${path}" fill="none" stroke="${colors[j]}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>`;
        if (coords.length < 36) svg += coords.map(([cx, cy]) =>
          `<circle cx="${cx}" cy="${cy}" r="3.3" fill="${colors[j]}" stroke="white" stroke-width="1.25"/>`).join("");
      }
    });
    el.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(series.map(s => s[1]).join(", "))} by date. Arrow keys for details" tabindex="0">
      ${svg}<path class="hover" stroke="#688090" stroke-dasharray="3 3"/></svg><div class="tip" role="status" hidden></div>`;
    const plot = el.querySelector("svg"), tip = el.querySelector(".tip"), cursor = el.querySelector(".hover");
    let index = 0;
    function show(i) {
      index = Math.max(0, Math.min(i, rows.length - 1));
      const row = rows[index];
      tip.innerHTML = `<b>${monthly ? label(row.day) : dateText(row.day)}</b>` +
        series.filter(([key]) => row[key] != null).map(([key, title]) => `${title} &nbsp; ${format(row[key])}`).join("<br>");
      if (row.gap) tip.innerHTML += "No delivered sales recorded";
      tip.hidden = false;
      tip.style.left = Math.max(0, Math.min(w - tip.offsetWidth, x(index) + (x(index) > w / 2 ? -tip.offsetWidth - 8 : 8))) + "px";
      tip.style.top = "8px";
      cursor.setAttribute("d", `M${x(index)} 14V${y(0)}`);
    }
    plot.onpointermove = event => show(Math.round((event.clientX - plot.getBoundingClientRect().left - pad) * (rows.length - 1) / (end - pad)));
    plot.onpointerleave = plot.onblur = () => { tip.hidden = true; cursor.removeAttribute("d"); };
    plot.onfocus = () => show(index);
    plot.onkeydown = event => {
      if (["ArrowLeft", "ArrowRight"].includes(event.key)) {
        event.preventDefault();
        show(index + (event.key === "ArrowRight" ? 1 : -1));
      }
    };
  }
  const observer = new ResizeObserver(draw);
  observers.push(observer);
  observer.observe(el);
}

function legend(names) {
  return `<div class="legend">${names.map((label, i) =>
    `<span><i style="background:${colors[i]}"></i>${label}</span>`).join("")}</div>`;
}

async function overview() {
  const [data, trends] = await Promise.all([
    get("/analytics/overview"), get("/analytics/sales-trends", { limit: 200 })
  ]);
  const rows = trends.items, metric = state.metric;
  const labels = { revenue: "Revenue", orders: "Orders", units: "Units sold" };
  const topCategories = data.categories.slice(0, 6);
  const months = [];
  for (const row of rows) {
    if (months.length) {
      const cursor = new Date(months.at(-1).day + "T00:00:00Z");
      cursor.setUTCMonth(cursor.getUTCMonth() + 1);
      while (cursor.toISOString().slice(0, 10) < row.period) {
        months.push({ day: cursor.toISOString().slice(0, 10), gap: true });
        cursor.setUTCMonth(cursor.getUTCMonth() + 1);
      }
    }
    months.push({ ...row, day: row.period });
  }
  const gap = months.length === rows.length ? "" : '<p class="note">Gaps mark months with no recorded delivered sales.</p>';
  const grain = rows.length > 1 ? labelRange(rows[0].period, rows.at(-1).period) : "Monthly";
  download(rows, "Monthly CSV", data.meta);
  view.innerHTML = metrics([
    ["Revenue", money(data.revenue, 2), "Merchandise excluding freight", "cash"],
    ["Orders", n(data.orders), "Delivered orders", "orders"],
    ["Units sold", n(data.units), "Delivered line items", "products"],
    ["Average order value", money(data.average_order_value, 2), "Revenue per order", "forecast"]
  ]) + `<div class="split">${panel(labels[metric] + " by month", grain + (metric === "revenue" ? " · BRL" : ""),
      '<div class="chart" id="trend"></div>' + gap, '<div id="trend-settings"></div>')}
      ${panel("Top categories", "By merchandise revenue", rank(topCategories, "category_name", "revenue", money))}
    </div>` +
    `<div class="split">${panel("Customer regions", "By delivery destination state",
      table(["State", "Orders", "Units", "Revenue"], data.regions.map(r =>
        [esc(r.state), n(r.orders), n(r.units), money(r.revenue, 2)])))}
      ${panel("Delivery performance", "Delivered orders with valid dates",
        `<div class="delivery"><strong>${n(data.avg_delivery_days, 1)} days</strong><small>Average time from purchase to delivery</small>
        <strong>${pct(data.late_pct)}</strong><small>Delivered after the estimated date</small></div>`)}
    </div>` + panel("Leading sellers", "Highest delivered merchandise revenue · Up to ten sellers",
      table(["Seller ID", "Orders", "Units", "Revenue"], data.sellers.map(s =>
        [`<code>${esc(s.seller_id)}</code>`, n(s.orders), n(s.units), money(s.revenue, 2)])));
  select("metric", "Monthly trend", labels, state.metric, $("#trend-settings"));
  chart("trend", months, [[metric, labels[metric]]],
    metric === "revenue" ? value => money(value, 2) : n, true);
}

function labelRange(first, last) {
  const opts = { month: "short", year: "numeric" };
  return dateText(first, opts) + " to " + dateText(last, opts);
}

async function products() {
  const params = { sort: state.sort, limit: pageSize, offset: state.offset, q: state.q };
  const [data, summary] = await Promise.all([get("/analytics/product-performance", params), get("/analytics/overview")]);
  if (!offline) search();
  const options = { top: "Most units sold", slow: "Fewest units sold", revenue: "Highest revenue" };
  select("sort", "Rank products by", options);
  download(data.items, "Page CSV", data.meta);
  const categories = [...summary.categories].sort((a, b) => b.units - a.units).slice(0, 6);
  const rows = data.items.map(row => [skuLink(row.product_id), nameOf(row.category_name),
    n(row.units), n(row.orders), money(row.revenue, 2)]);
  view.innerHTML = `<div class="split">
    ${panel(options[state.sort], "Open a product ID to inspect its demand forecast.",
      `<div id="paged">${table(["Product ID", "Category", "Units", "Orders", "Revenue"], rows, 2)}</div>`)}
    <div>${panel("Category comparison", "Units sold · All categories ranked, top six shown",
      rank(categories, "category_name", "units"))}
    <p class="note">Ranks use delivered units over the entire sales period. A low count could reflect a recent launch or limited availability.</p></div></div>`;
  pager(data);
}

async function forecast() {
  const catalog = await get("/analytics/product-performance", { sort: "top", limit: pageSize, offset: 0, q: "" });
  const sku = state.sku || catalog.items[0]?.product_id;
  if (!sku) throw new Error("No products have been loaded.");
  if (offline && !offline["/forecast/" + encodeURIComponent(sku) + "?"]) throw new Error("This product is outside the saved sample.");
  const data = await get("/forecast/" + encodeURIComponent(sku));
  const options = new Map(catalog.items.map(r => [r.product_id, r.product_id.slice(0, 12) + " · " + r.category_name.replaceAll("_", " ")]));
  if (!options.has(sku)) options.set(sku, sku.slice(0, 12) + " · " + data.product.category_name.replaceAll("_", " "));
  const picker = document.createElement("select");
  picker.setAttribute("aria-label", "Top products and current product");
  for (const [id, label] of options) picker.add(new Option(label, id));
  picker.value = sku;
  picker.onchange = () => { location.hash = "forecast/" + encodeURIComponent(picker.value); };
  controls.append(picker);
  const future = data.forecasts.filter(row => row.split === "future" && row.is_selected);
  const held = data.forecasts.filter(row => row.split === state.split);
  const model = future[0]?.model;
  const selected = held.filter(row => row.is_selected);
  const models = [...new Set(held.map(r => r.model))];
  const test = data.metrics.find(r => r.split === "test" && r.model === model);
  const warning = selected.length && test?.wape > 1 ?
    `<p class="caution"><strong>Test WAPE ${pct(test.wape * 100)}.</strong> The selected model’s absolute error exceeded observed demand across the test cohort. Review forecasts before making purchase decisions.</p>` : "";
  const metricsRows = data.metrics.filter(row => row.split === state.split).map(row =>
    [nameOf(row.model), n(row.observations), n(row.mae, 3), n(row.rmse, 3), pct(row.wape == null ? null : row.wape * 100)]);
  download(data.forecasts.map(row => ({ product_id: sku, ...row })), "Forecast CSV", data.meta);
  const series = [
    ...data.history.map(r => ({ day: r.demand_date, units: r.units })),
    ...future.map(r => ({ day: r.forecast_date, prediction: r.predicted_units }))
  ];
  view.innerHTML = metrics([
    ["Recent units", n(amount(data.history, "units")), "Last " + data.history.length + " observed days", "products"],
    [data.meta.horizon + "-day forecast", future.length ? n(amount(future, "predicted_units"), 1) : "–", "Gross purchase units", "forecast"],
    ["Forecast method", model ? nameOf(model) : "Unavailable", selected.length ? "Validation choice" : "Outside model cohort", "overview"],
    [nameOf(state.split) + " actuals", selected.length ? n(amount(selected, "actual_units")) : "–", "Observed units for this SKU", "orders"]
  ]) + warning + panel(`<code>${esc(sku)}</code> · ${nameOf(data.product.category_name)}`,
    "Daily purchase attempts include later cancellations. Forecast begins after " + dateText(data.meta.as_of) + ".",
    '<div class="chart" id="history"></div>', legend(["Observed", "Forecast"])) +
    `<div class="split">
      ${panel("Actual versus predicted", "Fixed-origin " + state.split + " window · Selected product",
        held.length ? legend(["Actual", ...models.map(nameOf)]) + '<div class="chart" id="backtest"></div>' :
        '<p class="muted">No holdout predictions for this product. The adjacent scores describe eligible products only.</p>',
        '<div id="split-filter"></div>')}
      ${panel("Model comparison", nameOf(state.split) + " · Full evaluation cohort",
        table(["Model", "Rows", "MAE", "RMSE", "WAPE"], metricsRows) +
        '<p class="note">MAE and RMSE are in units per product-day. WAPE is total absolute error divided by observed volume. Lower is better. Validation MAE determines the cohort model.</p>')}
    </div>` + panel("Forecast detail", "Expected units can be fractional.",
      table(["Date", "Method", "Predicted units"], future.map(r =>
        [dateText(r.forecast_date), nameOf(r.model), n(r.predicted_units, 3)])));
  select("split", "Holdout window", { test: "Test", validation: "Validation" }, state.split, $("#split-filter"));
  chart("history", series, [["units", "Observed"], ["prediction", "Forecast"]], value => n(value, 2));
  if (held.length) {
    const calendar = new Map();
    for (const row of held) {
      const day = row.forecast_date;
      if (!calendar.has(day)) calendar.set(day, { day, actual: row.actual_units });
      calendar.get(day)[row.model] = row.predicted_units;
    }
    chart("backtest", [...calendar.values()], [["actual", "Actual"], ...models.map(m => [m, nameOf(m)])], value => n(value, 2));
  }
}

async function inventory() {
  const positive = state.status === "buy";
  const path = positive ? "/inventory/recommendations" : "/inventory/status";
  const params = { limit: pageSize, offset: state.offset, q: state.q };
  if (state.status && !positive) params.status = state.status;
  const data = await get(path, params);
  const statusLabels = {
    "": "All stock", buy: "Replenishments only", critical: "Critical",
    reorder_soon: "Reorder soon", healthy: "Healthy", excess: "Excess", insufficient_data: "Insufficient data"
  };
  if (!offline) search();
  select("status", "Stock status", statusLabels);
  download(data.items, "Page CSV", data.meta);
  const styles = { critical: "bad", reorder_soon: "warn", healthy: "", excess: "blue", insufficient_data: "warn" };
  const rows = data.items.map(item => [
    skuLink(item.product_id),
    `<span class="tag ${styles[item.stock_status]}">${statusLabels[item.stock_status]}</span>`,
    n(item.reorder_quantity), n(item.on_hand), n(item.inventory_position), n(item.safety_stock, 1),
    n(item.reorder_point, 1), n(item.days_remaining, 1), n(item.avg_daily_demand, 2),
    n(item.forecast_units, 1), n(item.lead_time_days), esc(item.supplier_id)
  ]);
  const counts = data.status_counts;
  view.innerHTML = metrics([
    ["Products", n(data.total), "Matching current filters", "products"],
    ["Critical", n(counts.critical || 0), "At risk before resupply", "clock"],
    ["Reorder soon", n(counts.reorder_soon || 0), "At the replenishment trigger", "inventory"],
    ["Recommended units", n(data.total_reorder_units), "Total across all matches", "orders"]
  ]) + panel("Replenishment plan", "Simulated snapshot · Service factor " + n(data.meta.service_z, 2) + " · Open a product ID for its forecast.",
    `<div id="paged">${table(["Product ID", "Stock status", "Order qty", "On hand", "Position", "Safety stock",
      "Reorder point", "Days left", "Daily avg.", data.meta.horizon + "-day forecast", "Lead days", "Supplier"], rows, 2)}</div>
      <p class="note">Position equals stock on hand plus incoming units minus backorders. Days left uses delivered demand. Blank estimates indicate an undefined rate or insufficient history. Recommendations are a simulation only.</p>`);
  pager(data);
}

async function suppliers() {
  const data = await get("/suppliers/performance", { limit: 200 });
  const vendors = data.items;
  download(vendors, "Supplier CSV", data.meta);
  const deliveries = amount(vendors, "deliveries");
  const weighted = key => deliveries ? vendors.reduce((total, row) => total + row[key] * row.deliveries, 0) / deliveries : null;
  const rows = vendors.map(v => [esc(v.supplier_name), n(v.deliveries), n(v.lead_time_days), n(v.avg_lead_days, 1), pct(v.late_pct)]);
  view.innerHTML = metrics([
    ["Suppliers", n(data.total), "Simulated vendors", "suppliers"],
    ["Deliveries", n(deliveries), "Simulated receipts", "products"],
    ["Average lead time", n(weighted("avg_lead_days"), 1) + " days", "Weighted by receipts", "clock"],
    ["Late deliveries", pct(weighted("late_pct")), "After the expected date", "orders"]
  ]) + `<div class="split">
      ${panel("Supplier scorecard", "Simulated delivery records · Lead times in calendar days",
        table(["Supplier", "Receipts", "Planned days", "Actual days", "Late"], rows))}
      ${panel("Late delivery rate", "Share of late receipts by supplier", rank(vendors, "supplier_id", "late_pct", pct))}
    </div><p class="muted">These vendors are fictional and independent of Olist sellers. Late delivery and lead time evaluate different aspects of reliability.</p>`;
}

const offline = window.SUPPLYCHAIN_SNAPSHOT;
if (offline) {
  $(".docs").outerHTML = '<a class="docs" href="https://github.com/Shreenidhibalasubramanian/SupplyChainIQ" target="_blank" rel="noopener">View on GitHub ↗</a>';
  $("#foot").textContent = "Saved snapshot · First 12 rows per ranking. Inventory and suppliers are simulated.";
}
$(".skip").onclick = event => {
  event.preventDefault();
  $("#main").focus();
};
window.addEventListener("hashchange", route);
route();
