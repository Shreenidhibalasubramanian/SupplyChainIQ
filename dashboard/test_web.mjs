// Run with: node dashboard/test_web.mjs dist/SupplyChainIQ.html
// Read only JSON from the supplied snapshot. Run the repository's own app.js in a small DOM stub.
// This tests the UI logic and SVG structure. It does not assess pixels or browser compatibility.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { setImmediate } from "node:timers/promises";
import vm from "node:vm";

if (!process.argv[2]) throw new Error("Provide the HTML produced by python -m dashboard.build_offline");
const html = readFileSync(process.argv[2], "utf8");
const fixture = html.match(/window\.SUPPLYCHAIN_SNAPSHOT=(.*?);<\/script>/s);
assert.ok(fixture, "Missing saved API fixture");
const snapshot = JSON.parse(fixture[1]);
const script = readFileSync(new URL("./web/app.js", import.meta.url), "utf8");
const overview = snapshot["/analytics/overview?"];
const top = snapshot["/analytics/product-performance?sort=top&limit=12&offset=0&q="];
const inventory = snapshot["/inventory/status?limit=12&offset=0&q="];

function load() {
  const elements = new Map(), events = new Map();
  class Element {
    constructor(tag = "div") {
      this.tag = tag;
      this.children = [];
      this.attributes = {};
      this.style = {};
      this.nested = new Map();
      this.clientWidth = 720;
      this.clientHeight = 265;
      this.offsetWidth = 140;
    }
    set innerHTML(value) {
      this.markup = value;
      this.children = [];
      this.nested = new Map();
      for (const match of value.matchAll(/<([a-z]+)[^>]*\sid="([^"]+)"/g)) {
        elements.set("#" + match[2], new Element(match[1]));
      }
      this.firstElementChild = { textContent: "" };
    }
    get innerHTML() { return this.markup || ""; }
    querySelector(selector) {
      if (!this.nested.has(selector)) this.nested.set(selector, new Element(selector));
      return this.nested.get(selector);
    }
    querySelectorAll() { return []; }
    append(child) { this.children.push(child); }
    replaceChildren() { this.children = []; }
    setAttribute(name, val) { this.attributes[name] = val; }
    removeAttribute(name) { delete this.attributes[name]; }
    add(option) { this.children.push(option); }
    getBoundingClientRect() { return { left: 0 }; }
    remove() {}
    focus() { this.focused = true; }
  }

  for (const name of ["#main", "#view", "#source", "#credit", "#controls", "#foot", ".skip", ".docs", "nav", "h1"]) {
    assert.ok(html.includes(name.startsWith("#") ? `id="${name.slice(1)}"` :
      name.startsWith(".") ? `class="${name.slice(1)}"` : "<" + name), "Missing root element " + name);
    elements.set(name, new Element());
  }
  const element = key => {
    assert.ok(elements.has(key), "Missing DOM element " + key);
    return elements.get(key);
  };
  const location = {
    fragment: "",
    get hash() { return this.fragment; },
    set hash(value) { this.fragment = value.startsWith("#") ? value : "#" + value; }
  };
  const context = vm.createContext({
    document: { querySelector: element, createElement: tag => new Element(tag) },
    window: {
      SUPPLYCHAIN_SNAPSHOT: snapshot,
      scrollTo() {},
      addEventListener(name, callback) { events.set(name, callback); }
    },
    location, URLSearchParams, AbortController, DOMException,
    Option: class { constructor(text, value) { Object.assign(this, { text, value }); } },
    ResizeObserver: class {
      constructor(draw) { this.draw = draw; }
      observe() { this.draw(); }
      disconnect() {}
    }
  });
  vm.runInContext(script, context, { filename: "dashboard/web/app.js", timeout: 5000 });

  const content = () => element("#view").innerHTML;
  async function settled() {
    await setImmediate();
    assert.equal(element("#view").attributes["aria-busy"], "false");
    assert.doesNotMatch(content(), /Could not load|Loading metrics|NaN|[>"]undefined[<"]|Infinity/);
    assert.ok(content().includes("<section>"), "Expected visual panels");
  }
  async function navigate(hash, expectError = false) {
    location.hash = hash;
    events.get("hashchange")();
    if (expectError) {
      await setImmediate();
      assert.match(content(), /Could not load/);
    } else await settled();
  }
  async function choose(label, value, container = "#controls") {
    const input = element(container).children.find(item => item.attributes["aria-label"] === label);
    assert.ok(input?.children.some(option => option.value === value), "Unavailable option " + value);
    input.value = value;
    input.onchange();
    if (label === "Top products and current product") await navigate(location.hash);
    else await settled();
  }
  return { settled, navigate, choose, content, element };
}

function checkChart(el) {
  const svg = el.innerHTML.match(/<svg[\s\S]*?<\/svg>/)?.[0];
  assert.ok(svg, "Expected inline SVG");
  assert.match(svg, /viewBox="0 0 720 265"/);
  assert.match(svg, /<path d="M[\d.]+ [\d.]+[^"]*" fill="none" stroke="#[\da-f]+"/i);
  assert.doesNotMatch(svg, /NaN|undefined|Infinity|null/);
  const stack = [];
  for (const match of svg.matchAll(/<(\/?)(\w+)([^>]*)>/g)) {
    if (match[1]) assert.equal(stack.pop(), match[2], "Unbalanced SVG tags");
    else if (!match[3].endsWith("/")) stack.push(match[2]);
  }
  assert.deepEqual(stack, []);
  const plot = el.querySelector("svg"), tip = el.querySelector(".tip");
  plot.onfocus();
  assert.equal(tip.hidden, false);
  plot.onkeydown({ key: "ArrowRight", preventDefault() {} });
  plot.onpointermove({ clientX: 650 });
  assert.match(tip.innerHTML, /<b>.+<\/b>/);
  plot.onblur();
  assert.equal(tip.hidden, true);
}

test("Overview renders the published provenance, monthly series and metric selectors", async () => {
  const ui = load();
  await ui.settled();
  assert.match(ui.content(), /Revenue by month/);
  assert.ok(ui.content().includes(overview.orders.toLocaleString("en-US")));
  assert.ok(ui.element("nav").innerHTML.includes('href="#overview" aria-current="page"'));
  checkChart(ui.element("#trend"));
  if (overview.meta.source === "olist") {
    assert.match(ui.element("#credit").innerHTML, /kaggle.com.*CC BY-NC-SA 4.0/);
    assert.match(ui.content(), /Gaps mark months/);
    assert.equal(ui.element("#trend").innerHTML.match(/fill="url\(#area-trend\)"/g).length, 2);
  } else {
    assert.match(ui.element("#source").innerHTML, /Synthetic demo/);
  }
  await ui.choose("Monthly trend", "units", "#trend-settings");
  assert.match(ui.content(), /Units sold by month/);
  checkChart(ui.element("#trend"));
  await ui.choose("Monthly trend", "orders", "#trend-settings");
  assert.match(ui.content(), /Orders by month/);
});

test("Products switch between the three captured rankings and link to product URLs", async () => {
  const ui = load();
  await ui.settled();
  await ui.navigate("#products");
  for (const sort of ["slow", "revenue", "top"]) {
    await ui.choose("Rank products by", sort);
    const rows = snapshot[`/analytics/product-performance?sort=${sort}&limit=12&offset=0&q=`].items;
    for (const row of rows) assert.ok(ui.content().includes('href="#forecast/' + row.product_id + '"'));
    assert.match(ui.element("#paged").children[0].firstElementChild.textContent, /Saved sample/);
  }
});

test("Forecast renders actuals and forecasts, switches split and navigates to another SKU", async () => {
  const ui = load();
  await ui.settled();
  const first = top.items[0].product_id;
  await ui.navigate("#forecast/" + first);
  assert.ok(ui.content().includes(first));
  checkChart(ui.element("#history"));
  const data = snapshot["/forecast/" + first + "?"];
  const testRow = data.forecasts.find(r => r.split === "test" && r.is_selected);
  if (testRow) {
    checkChart(ui.element("#backtest"));
    const metric = data.metrics.find(r => r.model === testRow.model && r.split === "test");
    assert.equal(ui.content().includes("Review forecasts before making purchase decisions"), metric.wape > 1);
    await ui.choose("Holdout window", "validation", "#split-filter");
    assert.match(ui.content(), /Validation actuals/);
    checkChart(ui.element("#backtest"));
  }
  const other = top.items[1].product_id;
  await ui.choose("Top products and current product", other);
  assert.ok(ui.content().includes(other));
  await ui.navigate("#forecast/MISSING-ITEM", true);
  assert.match(ui.content(), /outside the saved sample/);
});

test("Inventory filters use the matching snapshots, suppliers remain visibly simulated", async () => {
  const ui = load();
  await ui.settled();
  await ui.navigate("#inventory");
  assert.ok(ui.content().includes(inventory.total.toLocaleString("en-US")));
  assert.match(ui.element("#source").innerHTML, /Simulated planning/);
  for (const status of ["critical", "reorder_soon", "healthy", "excess", "insufficient_data", "buy"]) {
    await ui.choose("Stock status", status);
    const rows = status === "buy" ? snapshot["/inventory/recommendations?limit=12&offset=0&q="] :
      snapshot["/inventory/status?limit=12&offset=0&q=&status=" + status];
    for (const row of rows.items) {
      assert.ok(ui.content().includes(row.product_id));
      assert.ok(status === "buy" ? row.reorder_quantity > 0 : row.stock_status === status);
    }
  }
  await ui.navigate("#suppliers");
  assert.match(ui.content(), /Simulated delivery records/);
  for (const vendor of snapshot["/suppliers/performance?limit=200"].items) {
    assert.ok(ui.content().includes(vendor.supplier_name));
  }
  await ui.navigate("#unknown");
  assert.match(ui.content(), /Revenue by month/);
});
