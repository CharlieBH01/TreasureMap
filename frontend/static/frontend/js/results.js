/* Results rendering: calculated-design card, Pareto chart + table + detail. */

import { configure, getResults } from "./api.js";

const OBJECTIVE_META = {
  U_total: { label: "U-value (total)", units: "W/m²K", intermediates: "thermal" },
  I_Util: { label: "Structural utilisation", units: "ratio", intermediates: "structural" },
  EC: { label: "Embodied carbon", units: "kgCO2e/m²", intermediates: "carbon" },
};

export function fmt(v) {
  if (v === null || v === undefined) return "—";
  if (typeof v !== "number") return String(v);
  if (Number.isInteger(v) && Math.abs(v) < 1e6) return String(v);
  const abs = Math.abs(v);
  if (abs !== 0 && (abs < 1e-3 || abs >= 1e6)) return v.toExponential(3);
  return Number(v.toPrecision(4)).toString();
}

/* ---------- calculated-design card ---------- */

export function renderCalculatedCard(container, result, { title = "Calculated façade characteristics" } = {}) {
  const card = document.createElement("div");
  card.className = "card";
  card.innerHTML = `<h2>${title}</h2>`;

  // One column per objective: the result tile with its own intermediate
  // values directly beneath it
  const columns = document.createElement("div");
  columns.className = "objective-columns";
  const limits = result.feasibility.limits;
  for (const [key, value] of Object.entries(result.objectives)) {
    const ok = result.feasibility[`${key}_ok`];
    const meta = OBJECTIVE_META[key] || { label: key, units: "", intermediates: null };
    const col = document.createElement("div");
    col.className = "objective-col";
    const tile = document.createElement("div");
    tile.className = `tile ${ok ? "ok" : "fail"}`;
    tile.innerHTML =
      `<div class="label">${meta.label}</div>` +
      `<div class="value">${fmt(value)} <small>${meta.units}</small></div>` +
      `<div class="limit">limit: ${fmt(limits[key])}</div>` +
      `<div class="verdict">${ok ? "PASS" : "EXCEEDS LIMIT"}</div>`;
    col.appendChild(tile);

    const group = result.intermediate?.[meta.intermediates];
    if (group) {
      const table = document.createElement("table");
      table.className = "kv";
      for (const [k, v] of Object.entries(group)) {
        const tr = document.createElement("tr");
        tr.innerHTML = `<td>${k}</td><td class="num">${fmt(v)}</td>`;
        table.appendChild(tr);
      }
      col.appendChild(table);
    }
    columns.appendChild(col);
  }
  card.appendChild(columns);
  container.appendChild(card);
  return card;
}

/* ---------- optimisation results (chart + table + detail) ---------- */

const MAX_TABLE_ROWS = 200;

/* A one-line summary of which search strategy the optimiser chose and why,
   reading strategy/space_count/sizing fields off the run result. */
function renderStrategyBanner(container, result) {
  if (!result?.strategy) return;
  const banner = document.createElement("div");
  banner.className = "banner info strategy-banner";

  let headline, detail;
  if (result.strategy === "exhaustive") {
    headline = `${fmt(result.n_designs)} designs — exhaustive search`;
    detail = "guaranteed optimal";
  } else {
    headline = `GA: pop ${fmt(result.pop_size)} × ${fmt(result.n_gen)} generations`;
    detail = result.space_count != null
      ? `heuristic search of ~${fmt(result.space_count)} possible designs`
      : "heuristic search of an unbounded design space";
  }

  banner.innerHTML =
    `<span class="strategy-headline">${headline}</span>` +
    `<span class="strategy-detail">${detail}</span>`;
  container.appendChild(banner);
}

export async function renderOptimisationResults(container, jobBody, { onLoadDesign, showToast, getTargets }) {
  const result = jobBody.result;
  container.innerHTML = "";

  if (jobBody.status === "cancelled") {
    const banner = document.createElement("div");
    banner.className = "banner warn";
    banner.textContent = result.strategy === "exhaustive"
      ? `Partial run — stopped early after ${result.n_evaluated} of ${result.n_designs} designs.`
      : `Partial run — stopped early at generation ${result.n_gen_completed} of ${result.n_gen}.`;
    container.appendChild(banner);
  }

  renderStrategyBanner(container, result);

  const card = document.createElement("div");
  card.className = "card";
  card.innerHTML =
    `<h2>Pareto front — ${result.pareto.length} designs` +
    `${result.n_infeasible ? ` (${result.n_infeasible} infeasible excluded)` : ""}</h2>`;
  const grid = document.createElement("div");
  grid.className = "results-grid";
  const chartEl = document.createElement("div");
  chartEl.id = "pareto-chart";
  const tableWrap = document.createElement("div");
  grid.append(chartEl, tableWrap);
  card.appendChild(grid);
  container.appendChild(card);

  const detailHost = document.createElement("div");
  container.appendChild(detailHost);

  // Dominated cloud from the per-job log (rank > 1 rows); degrade gracefully
  let dominated = [];
  try {
    const { status, body } = await getResults(jobBody.job_id);
    if (status === 200) {
      dominated = body.designs.filter(
        (d) => d.rank !== 1 &&
          d.objectives.U_total > 0 && d.objectives.U_total < 10 &&
          d.objectives.I_Util > 0 && d.objectives.I_Util < 10 &&
          d.objectives.EC > 0 && d.objectives.EC < 1e5);
    }
  } catch { /* chart shows front only */ }

  const state = { selected: null };
  drawChart(chartEl, result.pareto, dominated, (index) => select(index));
  const table = buildTable(tableWrap, result, (index) => select(index));

  async function select(index) {
    state.selected = index;
    table.highlight(index);
    const design = result.pareto[index];
    detailHost.innerHTML = "";
    const values = { ...result.fixed_values, ...design.variables };
    const { status, body } = await configure({
      values: wireValues(values),
      targets: getTargets ? getTargets() : undefined,
    });
    if (status !== 200 || body.status !== "calculated") {
      showToast(body?.detail || "Could not compute the design's full breakdown.", true);
      return;
    }
    const card = renderCalculatedCard(detailHost, body, {
      title: `Design ${index + 1} — full breakdown`,
    });
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "ghost";
    btn.textContent = "Load design into form";
    btn.addEventListener("click", () => onLoadDesign(values));
    card.appendChild(btn);
    detailHost.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
}

function wireValues(values) {
  const out = {};
  for (const [k, v] of Object.entries(values)) {
    if (v !== null && v !== undefined) out[k] = v; // bare scalar = fixed
  }
  return out;
}

function drawChart(el, pareto, dominated, onSelect) {
  const traces = [];
  if (dominated.length) {
    traces.push({
      type: "scatter3d",
      mode: "markers",
      name: "Dominated",
      x: dominated.map((d) => d.objectives.U_total),
      y: dominated.map((d) => d.objectives.I_Util),
      z: dominated.map((d) => d.objectives.EC),
      marker: { color: "steelblue", size: 3, opacity: 0.55 },
      hoverinfo: "skip",
    });
  }
  traces.push({
    type: "scatter3d",
    mode: "markers",
    name: "Pareto front",
    x: pareto.map((d) => d.objectives.U_total),
    y: pareto.map((d) => d.objectives.I_Util),
    z: pareto.map((d) => d.objectives.EC),
    customdata: pareto.map((_, i) => i),
    marker: { color: "#d62728", size: 5 },
    text: pareto.map((d, i) =>
      `Design ${i + 1}<br>` +
      Object.entries(d.variables).map(([k, v]) => `${k}: ${fmt(v)}`).join("<br>")),
    hovertemplate:
      "%{text}<br>U_total: %{x:.4f}<br>I_Util: %{y:.4f}<br>EC: %{z:.1f}<extra></extra>",
  });

  Plotly.newPlot(el, traces, {
    margin: { l: 0, r: 0, t: 10, b: 0 },
    scene: {
      xaxis: { title: { text: "U_total (W/m²K)" } },
      yaxis: { title: { text: "I_Utilisation" } },
      zaxis: { title: { text: "EC (kgCO2e/m²)" } },
    },
    legend: { x: 0, y: 1 },
  }, { responsive: true, displaylogo: false });

  el.on("plotly_click", (event) => {
    const point = event.points.find((p) => p.customdata !== undefined);
    if (point) onSelect(point.customdata);
  });
}

function buildTable(host, result, onSelect) {
  const columns = [
    ...Object.keys(OBJECTIVE_META).map((k) => ({ key: k, kind: "objective" })),
    ...result.variables.map((k) => ({ key: k, kind: "variable" })),
  ];
  const rows = result.pareto.map((d, index) => ({ index, design: d }));
  let sort = { key: "U_total", kind: "objective", dir: 1 };

  const table = document.createElement("table");
  table.className = "pareto";
  const note = document.createElement("p");
  note.className = "table-note";
  host.append(table, note);

  function value(row, col) {
    return col.kind === "objective"
      ? row.design.objectives[col.key]
      : row.design.variables[col.key];
  }

  function render() {
    rows.sort((a, b) => (value(a, sort) - value(b, sort)) * sort.dir);
    const head =
      "<thead><tr><th>#</th>" +
      columns.map((c) =>
        `<th data-key="${c.key}">${c.key}${sort.key === c.key ? (sort.dir > 0 ? " ▲" : " ▼") : ""}</th>`
      ).join("") +
      "</tr></thead>";
    const shown = rows.slice(0, MAX_TABLE_ROWS);
    const body =
      "<tbody>" +
      shown.map((row) =>
        `<tr data-index="${row.index}"><td>${row.index + 1}</td>` +
        columns.map((c) => `<td class="num">${fmt(value(row, c))}</td>`).join("") +
        "</tr>"
      ).join("") +
      "</tbody>";
    table.innerHTML = head + body;
    note.textContent = rows.length > MAX_TABLE_ROWS
      ? `Showing ${MAX_TABLE_ROWS} of ${rows.length} designs.` : "";

    table.querySelectorAll("thead th[data-key]").forEach((th) => {
      th.addEventListener("click", () => {
        const col = columns.find((c) => c.key === th.dataset.key);
        sort = sort.key === col.key
          ? { ...sort, dir: -sort.dir }
          : { key: col.key, kind: col.kind, dir: 1 };
        render();
      });
    });
    table.querySelectorAll("tbody tr").forEach((tr) => {
      tr.addEventListener("click", () => onSelect(Number(tr.dataset.index)));
    });
  }

  render();
  return {
    highlight(index) {
      table.querySelectorAll("tbody tr").forEach((tr) =>
        tr.classList.toggle("selected", Number(tr.dataset.index) === index));
    },
  };
}
