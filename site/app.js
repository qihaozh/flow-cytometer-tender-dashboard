"use strict";
const REGIONS = ["华东", "华南", "华北", "华中", "西南", "西北", "东北", "其他/未知"];
const TIERS = ["低 (<100万)", "中 (100–300万)", "高 (>300万)", "未公开"];
const FOCUS = ["BD碧迪", "贝克曼库尔特", "赛默飞", "Cytek", "迈瑞", "厦泰", "安捷伦(艾森)", "美天旎", "索尼"];
const DEVTYPES = ["光谱流式", "传统流式", "质谱流式"];
const USAGES = ["临床 CLC", "科研 RUO"];
const NONE = "__none";
const TYPES = ["中标/成交", "招标公告", "合同", "终止/废标", "更正"];
const PAGE = 50;
const PAGES = {
  dashboard: { crumb: "Dashboard · 数据看板", title: "中国流式细胞仪招投标 / 中标概览" },
  details: { crumb: "Records · 明细", title: "公告明细" },
};

// Professional, muted data-vendor palette.
const C = { blue: "#2f6bff", teal: "#12b3a8", amber: "#f5a524", ink: "#0f172a", muted: "#64748b", grid: "#eef1f6", axis: "#cbd5e1" };
const PALETTE = ["#2f6bff", "#12b3a8", "#f5a524", "#7c5cff", "#ef5d7a", "#22a6f2", "#94a3b8", "#0b1730"];
const FONT = '"Inter","SF Pro Text",-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif';
echarts.registerTheme("vendor", {
  color: PALETTE,
  textStyle: { fontFamily: FONT, color: C.ink },
  legend: { textStyle: { color: C.muted, fontSize: 11.5 }, itemWidth: 10, itemHeight: 10, icon: "roundRect" },
  tooltip: {
    backgroundColor: "rgba(11,23,48,.94)", borderWidth: 0, padding: [8, 12],
    textStyle: { color: "#e2e8f0", fontSize: 12 }, extraCssText: "border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.2);",
  },
  categoryAxis: { axisLine: { lineStyle: { color: C.axis } }, axisTick: { show: false }, axisLabel: { color: C.muted, fontSize: 11 }, splitLine: { show: false } },
  valueAxis: { axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: C.muted, fontSize: 11 }, splitLine: { lineStyle: { color: C.grid } }, nameTextStyle: { color: C.muted, fontSize: 11 } },
});

let ALL = [], META = {}, VIEW = [], page = 1, sortKey = "publish_date", sortDir = -1, current = "dashboard";
const charts = {};
let dateFrom, dateTo;
let modalChart = null;
const $ = (id) => document.getElementById(id);
const wan = (v) => v == null ? "" : (v / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 2 });
const yi = (v) => v >= 1e8 ? [(v / 1e8).toFixed(2), "亿"] : [(v / 1e4).toFixed(0), "万"];
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function loadJSON(name) {
  for (const p of [`data/${name}`, `../data/${name}`]) {
    try { const r = await fetch(p, { cache: "no-cache" }); if (r.ok) return r.json(); } catch (e) { /* try next */ }
  }
  throw new Error("无法加载 " + name);
}

function opts(sel, values, allLabel = "全部") {
  sel.innerHTML = `<option value="">${allLabel}</option>` + values.map((v) => `<option>${esc(v)}</option>`).join("");
}

function initFilters() {
  $("f-type").innerHTML = `<option value="">全部类型</option>` + TYPES.map((v) => `<option ${v === "中标/成交" ? "selected" : ""}>${v}</option>`).join("");
  const dateYears = [...new Set(ALL.map((r) => r.publish_date?.match(/^(\d{4})-/)?.[1]).filter(Boolean).map(Number))];
  dateFrom = initDateCalendar($("f-from").closest(".date-control"), dateYears, refresh);
  dateTo = initDateCalendar($("f-to").closest(".date-control"), dateYears, refresh);
  opts($("f-region"), REGIONS);
  fillProvinces();
  opts($("f-tier"), TIERS);
  const brandCount = {};
  ALL.forEach((r) => r.brands.forEach((b) => (brandCount[b] = (brandCount[b] || 0) + 1)));
  const others = Object.keys(brandCount).filter((b) => !FOCUS.includes(b)).sort((a, b) => brandCount[b] - brandCount[a]);
  $("f-brand").innerHTML = `<option value="">全部</option><optgroup label="重点品牌">${FOCUS.map((b) => `<option>${b}</option>`).join("")}</optgroup>` +
    `<optgroup label="其他">${others.map((b) => `<option>${esc(b)}</option>`).join("")}<option value="__none">未识别品牌</option></optgroup>`;
  const seriesCount = {};
  ALL.forEach((r) => r.series.forEach((x) => (seriesCount[x] = (seriesCount[x] || 0) + 1)));
  $("f-series").innerHTML = `<option value="">全部</option>` + Object.keys(seriesCount).sort((a, b) => seriesCount[b] - seriesCount[a])
    .map((x) => `<option>${esc(x)}</option>`).join("") + `<option value="${NONE}">未识别</option>`;
  $("f-devtype").innerHTML = `<option value="">全部</option>` + DEVTYPES.map((x) => `<option>${x}</option>`).join("") + `<option value="${NONE}">未识别</option>`;
  $("f-usage").innerHTML = `<option value="">全部</option>` + USAGES.map((x) => `<option>${x}</option>`).join("") + `<option value="${NONE}">未识别</option>`;
  ["f-type", "f-province", "f-tier", "f-brand", "f-series", "f-devtype", "f-usage", "f-dup"].forEach((id) => $(id).addEventListener("change", refresh));
  $("f-region").addEventListener("change", () => { fillProvinces(); refresh(); });
  $("f-reset").addEventListener("click", () => {
    dateFrom.reset(); dateTo.reset();
    ["f-region", "f-province", "f-tier", "f-brand", "f-series", "f-devtype", "f-usage"].forEach((id) => ($(id).value = ""));
    $("f-type").value = "中标/成交"; $("f-dup").checked = false; fillProvinces(); refresh();
  });
}

function fillProvinces() {
  const reg = $("f-region").value, cur = $("f-province").value;
  const ps = [...new Set(ALL.filter((r) => !reg || r.region === reg).map((r) => r.province).filter(Boolean))].sort((a, b) => a.localeCompare(b, "zh"));
  opts($("f-province"), ps);
  if (ps.includes(cur)) $("f-province").value = cur;
}

function filtered() {
  const f = {
    type: $("f-type").value, from: dateFrom.value, to: dateTo.value, region: $("f-region").value,
    prov: $("f-province").value, tier: $("f-tier").value, brand: $("f-brand").value, series: $("f-series").value,
    devtype: $("f-devtype").value, usage: $("f-usage").value, dup: $("f-dup").checked,
  };
  return ALL.filter((r) => {
    if (!f.dup && r.duplicate_of) return false;
    if (f.type && r.notice_type !== f.type) return false;
    if (f.from && (r.publish_date || "") < f.from) return false;
    if (f.to && (r.publish_date || "") > f.to) return false;
    if (f.region && r.region !== f.region) return false;
    if (f.prov && r.province !== f.prov) return false;
    if (f.tier && r.amount_tier !== f.tier) return false;
    if (f.brand === "__none" && r.brands.length) return false;
    if (f.brand && f.brand !== "__none" && !r.brands.includes(f.brand)) return false;
    if (!listMatch(f.series, r.series) || !listMatch(f.devtype, r.device_types)) return false;
    if (f.usage && (f.usage === NONE ? r.usage : r.usage !== f.usage)) return false;
    return true;
  });
}

// Multi-valued fields (a notice can name several brands / series / device types).
// When that dimension is filtered, its own chart shows only the selected label,
// so co-listed labels from the same notice don't reappear.
function labels(r, field, filterId) {
  const v = $(filterId).value;
  const list = r[field] || [];
  return v && v !== NONE ? list.filter((x) => x === v) : list;
}

function listMatch(v, list) {
  if (!v) return true;
  return v === NONE ? !list.length : list.includes(v);
}

function groupBy(rows, keyFn) {
  const m = new Map();
  rows.forEach((r) => {
    let keys = keyFn(r); if (!Array.isArray(keys)) keys = [keys];
    keys.forEach((k) => {
      if (k == null || k === "") return;
      const g = m.get(k) || { n: 0, amt: 0 }; g.n++; g.amt += r.award_amount || 0; m.set(k, g);
    });
  });
  return m;
}

function chart(id) { return charts[id] || (charts[id] = echarts.init($(id), "vendor")); }

const barGrad = (a, b) => new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: a }, { offset: 1, color: b }]);
const barGradH = (a, b) => new echarts.graphic.LinearGradient(0, 0, 1, 0, [{ offset: 0, color: b }, { offset: 1, color: a }]);

function barChart(id, entries, { horizontal = false, amount = !horizontal, onClick } = {}) {
  const c = chart(id);
  const names = entries.map((e) => e[0]);
  const byName = new Map(entries);
  const cat = { type: "category", data: names, inverse: horizontal,
    axisLabel: { interval: 0, rotate: horizontal ? 0 : (names.length > 8 ? 45 : 0), width: horizontal ? 130 : 70, overflow: "truncate" } };
  const grad = horizontal ? barGradH : barGrad;
  const series = [{ name: "公告数", type: "bar", barMaxWidth: horizontal ? 14 : 22, data: entries.map((e) => e[1].n),
    itemStyle: { color: grad(C.blue, "#7aa2ff"), borderRadius: horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0] },
    label: horizontal ? { show: true, position: "right", color: C.muted, fontSize: 11 } : undefined }];
  if (amount) series.push({ name: "金额(万元)", type: "bar", barMaxWidth: 22, yAxisIndex: 1,
    data: entries.map((e) => +(e[1].amt / 1e4).toFixed(1)),
    itemStyle: { color: grad(C.teal, "#7fd9d2"), borderRadius: [4, 4, 0, 0] } });
  const val = [{ type: "value", name: horizontal ? "" : "数量", axisLabel: horizontal ? { show: false } : undefined }, ...(amount ? [{ type: "value", name: "万元", splitLine: { show: false } }] : [])];
  c.setOption({
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(47,107,255,.06)" } },
      formatter: (ps) => { const g = byName.get(ps[0].name); return `<b>${esc(ps[0].name)}</b><br>公告数 ${g.n}<br>中标金额 ${(g.amt / 1e4).toLocaleString("zh-CN", { maximumFractionDigits: 1 })} 万`; } },
    legend: amount ? { top: 0, left: "center" } : { show: false },
    grid: { left: horizontal ? 140 : 46, right: horizontal ? 36 : 54, top: horizontal ? 10 : 40, bottom: horizontal ? 10 : (names.length > 8 ? 64 : 28), containLabel: !horizontal },
    xAxis: horizontal ? val : cat, yAxis: horizontal ? cat : val, series,
  }, true);
  c.off("click"); if (onClick) c.on("click", (p) => onClick(p.name));
}

function renderKpis(rows) {
  const amt = rows.filter((r) => r.award_amount != null);
  const total = amt.reduce((s, r) => s + r.award_amount, 0);
  const sorted = amt.map((r) => r.award_amount).sort((a, b) => a - b);
  const median = sorted.length ? sorted[Math.floor(sorted.length / 2)] : null;
  const winners = new Set(rows.flatMap((r) => r.winners));
  const buyers = new Set(rows.map((r) => r.buyer).filter(Boolean));
  const withBrand = rows.filter((r) => r.brands.length).length;
  const [tv, tu] = total ? yi(total) : ["—", ""];
  const pct = (n) => rows.length ? Math.round(100 * n / rows.length) + "%" : "—";
  const kpis = [
    ["公告数", rows.length.toLocaleString(), "", $("f-type").value || "全部类型", C.blue],
    ["中标总金额", tv, tu, `${amt.length} 条含金额 · 覆盖 ${pct(amt.length)}`, C.teal],
    ["中位中标金额", median != null ? wan(median) : "—", median != null ? "万" : "", "平均 " + (amt.length ? wan(total / amt.length) + " 万" : "—"), C.amber],
    ["采购单位", buyers.size.toLocaleString(), "家", "去重计数", "#7c5cff"],
    ["中标单位", winners.size.toLocaleString(), "家", "多为经销 / 代理商", "#ef5d7a"],
    ["识别出品牌", withBrand.toLocaleString(), "条", `占比 ${pct(withBrand)}`, "#22a6f2"],
  ];
  $("kpis").innerHTML = kpis.map(([l, v, u, h, c]) =>
    `<div class="kpi" style="--kc:${c}"><div class="l">${l}</div><div class="v">${v}<small>${u}</small></div><div class="h">${esc(h)}</div></div>`).join("");
}

function donut(id, entries, colors, onClick, extra = {}) {
  const c = chart(id);
  c.setOption({
    tooltip: { trigger: "item", formatter: (p) => `${esc(p.name)}<br>${p.value} 条（${p.percent}%）` },
    legend: { bottom: 0 }, color: colors,
    series: [{ type: "pie", radius: ["46%", "72%"], center: ["50%", "46%"], padAngle: 2,
      itemStyle: { borderRadius: 6, borderColor: "#fff", borderWidth: 2 },
      data: entries.map(([name, value]) => ({ name, value })),
      label: { formatter: "{b|{b}}\n{c|{c} 条}", rich: { b: { color: C.muted, fontSize: 11 }, c: { color: C.ink, fontWeight: 600, fontSize: 12.5, padding: [3, 0, 0, 0] } } } }],
    ...extra,
  }, true);
  c.off("click"); c.on("click", (p) => onClick(p.name));
}

function renderInstrumentCharts(rows) {
  const dt = DEVTYPES.map((t) => [t, rows.filter((r) => labels(r, "device_types", "f-devtype").includes(t)).length]).filter((e) => e[1]);
  const dtNone = rows.filter((r) => !r.device_types.length).length;
  donut("c-devtype", dtNone ? [...dt, ["未识别", dtNone]] : dt, ["#7c5cff", C.blue, C.amber, "#cbd5e1"],
    (n) => { $("f-devtype").value = n === "未识别" ? NONE : n; refresh(); });

  const ser = [...groupBy(rows, (r) => labels(r, "series", "f-series"))].sort((a, b) => b[1].n - a[1].n).slice(0, 15);
  const serNone = rows.filter((r) => !r.series.length);
  barChart("c-series", serNone.length ? [...ser, ["未识别", { n: serNone.length, amt: serNone.reduce((s, r) => s + (r.award_amount || 0), 0) }]] : ser, {
    horizontal: true, onClick: (n) => { $("f-series").value = n === "未识别" ? NONE : n; refresh(); },
  });

  // Usage: stacked by inference basis so readers see how each share was inferred.
  const BASES = ["型号注册属性", "标题关键词", "采购单位类型"];
  const cats = [...USAGES, "未识别"];
  const cu = chart("c-usage");
  cu.setOption({
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(47,107,255,.06)" } } },
    legend: { top: 0, left: "center" }, grid: { left: 40, right: 20, top: 44, bottom: 28 },
    xAxis: { type: "category", data: cats }, yAxis: { type: "value" },
    series: [...BASES.map((b, i) => ({ name: "依据：" + b, type: "bar", stack: "u", barMaxWidth: 56,
      itemStyle: { color: [C.blue, C.teal, "#94a3b8"][i] },
      data: cats.map((u) => rows.filter((r) => r.usage === u && r.usage_basis === b).length) })),
      { name: "未识别", type: "bar", stack: "u", barMaxWidth: 56, itemStyle: { color: "#e2e8f0" },
        data: cats.map((u) => (u === "未识别" ? rows.filter((r) => !r.usage).length : 0)) }],
  }, true);
  cu.off("click"); cu.on("click", (p) => { $("f-usage").value = p.name === "未识别" ? NONE : p.name; refresh(); });
}

function renderCharts(rows) {
  const reg = groupBy(rows, (r) => r.region);
  barChart("c-region", REGIONS.filter((k) => reg.has(k)).map((k) => [k, reg.get(k)]), {
    onClick: (n) => { $("f-region").value = n; fillProvinces(); refresh(); },
  });
  const prov = [...groupBy(rows, (r) => r.province)].sort((a, b) => b[1].n - a[1].n);
  barChart("c-province", prov, { onClick: (n) => { $("f-province").value = n; refresh(); } });

  const tier = groupBy(rows.filter((r) => r.amount_tier), (r) => r.amount_tier);
  chart("c-tier").setOption({
    tooltip: { trigger: "item", formatter: (p) => `${p.name}<br>${p.value} 条（${p.percent}%）<br>金额 ${yi(tier.get(p.name).amt).join(" ")}` },
    legend: { bottom: 0 }, color: [C.blue, C.teal, C.amber, "#cbd5e1"],
    series: [{ type: "pie", radius: ["46%", "72%"], center: ["50%", "46%"], padAngle: 2,
      itemStyle: { borderRadius: 6, borderColor: "#fff", borderWidth: 2 },
      data: TIERS.filter((t) => tier.has(t)).map((t) => ({ name: t, value: tier.get(t).n })),
      label: { formatter: "{b|{b}}\n{c|{c} 条}", rich: { b: { color: C.muted, fontSize: 11 }, c: { color: C.ink, fontWeight: 600, fontSize: 12.5, padding: [3, 0, 0, 0] } } } }],
  }, true);
  chart("c-tier").off("click"); chart("c-tier").on("click", (p) => { $("f-tier").value = p.name; refresh(); });

  const months = [...groupBy(rows, (r) => (r.publish_date || "").slice(0, 7))].sort((a, b) => a[0].localeCompare(b[0]));
  chart("c-trend").setOption({
    tooltip: { trigger: "axis" }, legend: { top: 0, left: "center" }, grid: { left: 46, right: 54, top: 40, bottom: 44 },
    xAxis: { type: "category", data: months.map((m) => m[0]) },
    yAxis: [{ type: "value", name: "数量" }, { type: "value", name: "万元", splitLine: { show: false } }],
    dataZoom: [{ type: "inside" }, { type: "slider", height: 14, bottom: 6, borderColor: "transparent", backgroundColor: "#f3f5f9",
      fillerColor: "rgba(47,107,255,.12)", handleStyle: { color: C.blue }, textStyle: { color: C.muted, fontSize: 10 } }],
    series: [
      { name: "金额(万元)", type: "bar", yAxisIndex: 1, barMaxWidth: 14, data: months.map((m) => +(m[1].amt / 1e4).toFixed(1)),
        itemStyle: { color: barGrad("#7fd9d2", "rgba(18,179,168,.25)"), borderRadius: [3, 3, 0, 0] } },
      { name: "公告数", type: "line", smooth: true, symbol: "none", data: months.map((m) => m[1].n), lineStyle: { width: 2.4, color: C.blue },
        areaStyle: { color: barGrad("rgba(47,107,255,.22)", "rgba(47,107,255,0)") } },
    ],
  }, true);

  const brands = [...groupBy(rows, (r) => labels(r, "brands", "f-brand"))].sort((a, b) => b[1].n - a[1].n).slice(0, 15);
  const nob = rows.filter((r) => !r.brands.length);
  barChart("c-brand", nob.length ? [...brands, ["未识别", { n: nob.length, amt: nob.reduce((s, r) => s + (r.award_amount || 0), 0) }]] : brands, {
    horizontal: true, onClick: (n) => { $("f-brand").value = n === "未识别" ? "__none" : n; refresh(); },
  });
  const win = [...groupBy(rows, (r) => r.winners)].sort((a, b) => b[1].n - a[1].n || b[1].amt - a[1].amt).slice(0, 15);
  barChart("c-winner", win, { horizontal: true });
  const buy = [...groupBy(rows, (r) => r.buyer)].sort((a, b) => b[1].n - a[1].n).slice(0, 15);
  barChart("c-buyer", buy, { horizontal: true });
  renderInstrumentCharts(rows);

  const topBrands = [...groupBy(rows, (r) => labels(r, "brands", "f-brand"))].sort((a, b) => b[1].n - a[1].n).slice(0, 12).map((e) => e[0]);
  chart("c-brand-region").setOption({
    tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(47,107,255,.06)" } } },
    legend: { top: 0, left: "center" }, grid: { left: 40, right: 16, top: 36, bottom: 50 },
    xAxis: { type: "category", data: topBrands, axisLabel: { interval: 0, rotate: 20 } }, yAxis: { type: "value" },
    series: REGIONS.map((reg) => ({ name: reg, type: "bar", stack: "r", barMaxWidth: 34,
      data: topBrands.map((b) => rows.filter((r) => r.region === reg && labels(r, "brands", "f-brand").includes(b)).length) })),
  }, true);
}

function render() {
  const s = $("f-type").value || "全部类型";
  $("scope").innerHTML = `当前范围 <b>${esc(s)}</b> · <b>${VIEW.length.toLocaleString()}</b> 条`;
  if (current === "dashboard") {
    renderKpis(VIEW);
    try { renderCharts(VIEW); } catch (e) { console.error("chart render failed", e); }
    Object.values(charts).forEach((c) => c.resize());
  }
  renderTable();
}

function renderTable() {
  const rows = [...VIEW].sort((a, b) => {
    let x = a[sortKey], y = b[sortKey];
    if (Array.isArray(x)) x = x.join(); if (Array.isArray(y)) y = y.join();
    if (x == null || x === "") return 1; if (y == null || y === "") return -1;
    return (x > y ? 1 : x < y ? -1 : 0) * sortDir;
  });
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  page = Math.min(page, pages);
  $("t-count").textContent = `共 ${rows.length.toLocaleString()} 条 · 点击表头排序`;
  document.querySelectorAll("#tbl th").forEach((th) => th.className = (th.dataset.k === sortKey ? (sortDir > 0 ? "sorted-asc" : "sorted-desc") : "") + (th.dataset.k === "award_amount" ? " num" : ""));
  $("tbl").querySelector("tbody").innerHTML = rows.slice((page - 1) * PAGE, page * PAGE).map((r) => `<tr>
    <td class="nowrap">${r.publish_date || ""}</td>
    <td><span class="tag t-${esc(r.notice_type)}">${esc(r.notice_type)}</span></td>
    <td class="title"><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.title)}</a>${r.source_link ? `<a class="src" href="${esc(r.source_link)}" target="_blank" rel="noopener">原文 ↗</a>` : ""}${r.project_code ? `<div class="muted mono">${esc(r.project_code)}</div>` : ""}</td>
    <td>${esc(r.buyer || "")}</td>
    <td>${esc(r.region)}<div class="muted">${esc(r.province || "")}</div></td>
    <td>${r.winners.map(esc).join("<br>")}</td>
    <td class="num">${wan(r.award_amount)}${r.amount_note === "sum-of-packages" ? '<div class="muted">多包合计</div>' : ""}${r.budget && r.award_amount == null ? `<div class="muted">预算 ${wan(r.budget)}</div>` : ""}</td>
    <td class="nowrap">${esc(r.amount_tier || "")}</td>
    <td>${r.brands.map((b) => `<span class="tag">${esc(b)}</span>`).join("")}${r.series.map((x) => `<div class="series">${esc(x)}</div>`).join("")}<div class="muted">${esc(r.models.join("；"))}</div></td>
    <td class="nowrap">${r.device_types.length ? r.device_types.map((t) => `<span class="tag dt">${esc(t)}</span>`).join("") : '<span class="muted">未识别</span>'}<div>${r.usage ? `<span class="tag us" title="推断依据：${esc(r.usage_basis)}">${esc(r.usage)}</span><div class="muted">推断：${esc(r.usage_basis)}</div>` : '<span class="muted">用途未识别</span>'}</div></td>
  </tr>`).join("");
  $("pager").innerHTML = `<button class="btn ghost" ${page <= 1 ? "disabled" : ""} data-p="${page - 1}">上一页</button><span>${page} / ${pages}</span><button class="btn ghost" ${page >= pages ? "disabled" : ""} data-p="${page + 1}">下一页</button>`;
}

function downloadCSV() {
  const cols = [["publish_date", "发布日期"], ["notice_type", "类型"], ["title", "项目名称"], ["buyer", "采购单位"], ["region", "大区"], ["province", "省份"],
    ["winners", "中标单位"], ["award_amount", "中标金额(元)"], ["amount_tier", "金额档"], ["budget", "预算(元)"],
    ["brands", "品牌"], ["models", "型号"], ["series", "型号系列"], ["device_types", "设备类型"], ["usage", "用途(推断)"], ["usage_basis", "用途推断依据"], ["project_code", "项目编号"], ["url", "公告链接"], ["source_link", "原文链接"]];
  const q = (v) => `"${String(Array.isArray(v) ? v.join("；") : v ?? "").replace(/"/g, '""')}"`;
  const csv = "\ufeff" + cols.map((c) => c[1]).join(",") + "\n" + VIEW.map((r) => cols.map((c) => q(r[c[0]])).join(",")).join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  a.download = `流式细胞仪招投标_${new Date().toISOString().slice(0, 10)}.csv`; a.click();
}

// ---------- expand (zoom) ----------
const EXPAND_ICON = '<svg viewBox="0 0 24 24"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>';

function initExpand() {
  document.querySelectorAll(".card[data-chart]").forEach((card) => {
    const btn = document.createElement("button");
    btn.className = "icon-btn expand"; btn.title = "放大查看"; btn.setAttribute("aria-label", "放大查看");
    btn.innerHTML = EXPAND_ICON;
    btn.addEventListener("click", () => openModal(card.dataset.chart, card.querySelector("h3").textContent));
    card.querySelector(".card-head").appendChild(btn);
  });
  $("modal-close").addEventListener("click", closeModal);
  $("modal").addEventListener("click", (e) => { if (e.target === $("modal")) closeModal(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });
  window.addEventListener("resize", () => modalChart && modalChart.resize());
}

function openModal(id, title) {
  const src = charts[id];
  if (!src) return;
  $("modal-title").textContent = title;
  $("modal").hidden = false;
  modalChart = echarts.init($("modal-chart"), "vendor");
  const opt = src.getOption();
  // Larger canvas: let long category labels breathe.
  (opt.yAxis || []).forEach((a) => { if (a.type === "category" && a.axisLabel) a.axisLabel.width = 260; });
  (opt.grid || []).forEach((g) => { if (g.left === 140) g.left = 270; });
  modalChart.setOption(opt, true);
}

function closeModal() {
  if ($("modal").hidden) return;
  $("modal").hidden = true;
  if (modalChart) { modalChart.dispose(); modalChart = null; }
}

// ---------- routing ----------
function showPage(name) {
  if (!PAGES[name]) name = "dashboard";
  current = name;
  document.querySelectorAll(".nav-item").forEach((a) => a.classList.toggle("active", a.dataset.page === name));
  $("page-dashboard").hidden = name !== "dashboard";
  $("page-details").hidden = name !== "details";
  $("crumb").textContent = PAGES[name].crumb;
  $("page-title").textContent = PAGES[name].title;
  closeModal();
  render();
}

function refresh() { VIEW = filtered(); page = 1; render(); }

async function main() {
  try {
    [ALL, META] = await Promise.all([loadJSON("announcements.json"), loadJSON("meta.json")]);
  // Tolerate older data files that lack newer fields instead of crashing the page.
  ALL.forEach((r) => {
    ["brands", "models", "winners", "series", "device_types"].forEach((k) => { if (!Array.isArray(r[k])) r[k] = []; });
    if (r.usage === undefined) r.usage = null;
  });
  } catch (e) { document.body.insertAdjacentHTML("afterbegin", `<p style="color:red;padding:20px">${esc(e.message)}</p>`); return; }
  const upd = new Date(META.generated_at);
  $("updated").innerHTML = `数据更新<br><b style="color:#e2e8f0">${upd.toLocaleString("zh-CN", { hour12: false })}</b><br>覆盖 ${META.date_range ? META.date_range.join(" ~ ") : ""}`;
  $("meta-note").textContent = `当前数据共 ${META.relevant_records} 条相关公告（中标/成交去重后 ${META.awards_unique} 条）。`;
  initFilters();
  initExpand();
  document.querySelectorAll("#tbl th").forEach((th) => th.addEventListener("click", () => {
    if (sortKey === th.dataset.k) sortDir = -sortDir; else { sortKey = th.dataset.k; sortDir = -1; }
    renderTable();
  }));
  $("pager").addEventListener("click", (e) => { if (e.target.dataset.p) { page = +e.target.dataset.p; renderTable(); } });
  $("dl-csv").addEventListener("click", downloadCSV);
  window.addEventListener("resize", () => Object.values(charts).forEach((c) => c.resize()));
  window.addEventListener("hashchange", () => showPage(location.hash.slice(1)));
  VIEW = filtered();
  showPage(location.hash.slice(1));
}
main();
