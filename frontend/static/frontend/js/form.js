/* Registry-driven configurator form.

   Builds one collapsible <details> per parameter group (filtered to the
   selected facade type), one row per parameter with a fixed/range toggle,
   and produces the FacadeConfig JSON wire payload.

   Special behaviours:
   - The facade-type selector renders at the top of the General information
     section (this module owns it).
   - section_row: fixed mode is a profile dropdown (depth × flange × gauge);
     range mode is a depth range (mm) converted to the matching catalogue rows.
   - sfs_insulation_depth choices are live-filtered to the section depth.
   - The build-up group renders as a layer table from registry.buildup_layers.
   - SFS location swaps stud spacing (oversail) for stud count (infill). */

// Parameters whose visibility depends on another parameter's fixed value
const CONDITIONS = {
  sfs_h_sfs: (state) => state.sfs_location === "infill",
  n_studs_hor: (state) => state.sfs_location === "infill",
  stud_spacing_vert: (state) => state.sfs_location !== "infill",
};

export class ConfiguratorForm {
  constructor(registry, container, { onRangesChanged } = {}) {
    this.registry = registry;
    this.container = container;
    this.onRangesChanged = onRangesChanged || (() => {});
    this.rows = new Map(); // key -> row controller
    this.facadeType = registry.facade_types[0];
    this.groupEls = new Map();
    this.sectionByRow = new Map((registry.sections || []).map((s) => [s.row, s]));
    this.matchOn = true;  // default: match insulation to profile depth when section ranged
    this.build();
  }

  /* ---------- construction ---------- */

  build() {
    this.container.innerHTML = "";
    for (const group of this.registry.groups) {
      const isBuildup = group.key === "buildup";
      const params = this.registry.parameters.filter((p) => p.group === group.key);
      if (!params.length && group.key !== "general") continue;
      const details = document.createElement("details");
      details.className = "group";
      details.open = true;
      details.dataset.group = group.key;
      const summary = document.createElement("summary");
      summary.innerHTML = `<span>${group.label}</span><span class="group-count"></span>`;
      details.appendChild(summary);

      if (group.key === "general") this.buildFacadeTypeRow(details);

      if (isBuildup) {
        this.buildLayerTable(details, params);
      } else {
        for (const spec of this.orderParams(group.key, params)) {
          const row = this.buildRow(spec);
          this.rows.set(spec.key, row);
          details.appendChild(row.el);
        }
      }
      this.groupEls.set(group.key, details);
      this.container.appendChild(details);
    }
    this.applyFacadeType(this.facadeType.key);
    this.refreshConditions();
    this.updateInsulationChoices();
    this.notifyRanges();
  }

  sectionRanged() {
    return this.rows.get("section_row")?.mode === "range";
  }

  orderParams(groupKey, params) {
    // match_insulation_to_section is not a standalone row — it renders as a
    // checkbox on the insulation depth row. facade_type is rendered by the
    // dedicated picker (buildFacadeTypeRow), not as a general-info row.
    params = params.filter(
      (p) => p.key !== "match_insulation_to_section" && p.key !== "facade_type");
    // sfs_location drives the visible stud parameter — keep it on top
    if (groupKey !== "sfs") return params;
    return [...params].sort(
      (a, b) => (a.key === "sfs_location" ? -1 : 0) - (b.key === "sfs_location" ? -1 : 0));
  }

  buildFacadeTypeRow(details) {
    const el = document.createElement("div");
    el.className = "param";
    const label = document.createElement("div");
    label.className = "param-label";
    label.innerHTML = `<span class="name">Façade type</span>` +
      `<span class="meta">${this.facadeType.description || ""}</span>`;
    el.appendChild(label);
    el.appendChild(document.createElement("div")); // toggle slot (none)
    const controls = document.createElement("div");
    controls.className = "param-controls";
    const select = document.createElement("select");
    for (const ftype of this.registry.facade_types) {
      const opt = document.createElement("option");
      opt.value = ftype.key;
      opt.textContent = ftype.label;
      select.appendChild(opt);
    }
    select.addEventListener("change", () => this.applyFacadeType(select.value));
    this.facadeTypeSelect = select;
    controls.appendChild(select);
    el.appendChild(controls);
    details.appendChild(el);
  }

  /* The toggle + controls + error cluster, mountable anywhere (row or cell) */
  createCluster(spec, { compact = false } = {}) {
    const row = { spec, mode: "fixed", error: null };

    const toggleWrap = document.createElement("div");
    if (spec.rangeable) {
      const toggle = document.createElement("div");
      toggle.className = `mode-toggle${compact ? " compact" : ""}`;
      for (const mode of ["fixed", "range"]) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = mode;
        btn.dataset.mode = mode;
        if (mode === row.mode) btn.classList.add("active");
        btn.addEventListener("click", () => this.setMode(row, mode));
        toggle.appendChild(btn);
      }
      row.toggleEl = toggle;
      toggleWrap.appendChild(toggle);
    }
    row.toggleWrap = toggleWrap;

    const controls = document.createElement("div");
    controls.className = "param-controls";
    row.controlsEl = controls;

    const errorEl = document.createElement("p");
    errorEl.className = "param-error";
    errorEl.hidden = true;
    row.errorEl = errorEl;

    this.renderControls(row);
    return row;
  }

  buildRow(spec) {
    const el = document.createElement("div");
    el.className = "param";
    el.dataset.key = spec.key;

    const label = document.createElement("div");
    label.className = "param-label";
    const units = spec.units && spec.units !== "-" ? ` <span class="units">(${spec.units})</span>` : "";
    label.innerHTML =
      `<span class="name">${spec.label}${units}</span>` +
      `<span class="meta">default: ${formatDefault(this.sectionByRow, spec)}</span>`;
    el.appendChild(label);

    const row = this.createCluster(spec);
    row.el = el;
    el.appendChild(row.toggleWrap);
    el.appendChild(row.controlsEl);
    el.appendChild(row.errorEl);
    return row;
  }

  buildLayerTable(details, params) {
    const registered = new Set();
    const table = document.createElement("table");
    table.className = "layer-table";
    table.innerHTML =
      "<thead><tr><th>Layer</th><th>Thickness (m)</th><th>Conductivity / Resistance</th></tr></thead>";
    const tbody = document.createElement("tbody");

    const mountCell = (tr, key) => {
      const td = document.createElement("td");
      tr.appendChild(td);
      if (!key) return;
      const spec = this.registry.parameters.find((p) => p.key === key);
      const row = this.createCluster(spec, { compact: true });
      row.el = td;
      td.dataset.key = key;
      td.appendChild(row.toggleWrap);
      td.appendChild(row.controlsEl);
      td.appendChild(row.errorEl);
      this.rows.set(key, row);
      registered.add(key);
    };

    for (const layer of this.registry.buildup_layers) {
      const tr = document.createElement("tr");
      if (layer.kind === "pseudo") {
        tr.className = "pseudo-layer";
        tr.innerHTML =
          `<td colspan="3">${layer.label} — <em>${layer.note}</em></td>`;
      } else {
        const labelTd = document.createElement("td");
        labelTd.className = "layer-name";
        const kindNote = layer.value_kind === "resistance" ? " (resistance, m²K/W)" : " (W/mK)";
        labelTd.innerHTML = `${layer.label}<span class="meta">${layer.kind === "surface" ? "" : kindNote}</span>`;
        tr.appendChild(labelTd);
        mountCell(tr, layer.thickness_key || null);
        mountCell(tr, layer.value_key);
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    details.appendChild(table);

    // Any group params not referenced by the layer table render as normal rows
    for (const spec of params) {
      if (registered.has(spec.key)) continue;
      const row = this.buildRow(spec);
      this.rows.set(spec.key, row);
      details.appendChild(row.el);
    }
  }

  setMode(row, mode) {
    if (row.mode === mode) return;
    row.mode = mode;
    for (const btn of row.toggleEl.querySelectorAll("button")) {
      btn.classList.toggle("active", btn.dataset.mode === mode);
    }
    this.renderControls(row);
    if (row.spec.key === "section_row") {
      this.renderControls(this.rows.get("sfs_insulation_depth"));  // show/hide match tick
      this.updateInsulationChoices();
    }
    this.notifyRanges();
  }

  setMatch(on) {
    this.matchOn = on;
    this.renderControls(this.rows.get("sfs_insulation_depth"));
    this.notifyRanges();
  }

  renderControls(row) {
    const { spec, controlsEl } = row;
    controlsEl.innerHTML = "";
    row.fixedInput = row.loInput = row.hiInput = row.setInputs =
      row.depthLo = row.depthHi = undefined;
    row.derived = false;

    // The insulation row carries the "match to profile depth" tick (only while
    // the section is being searched). Ticked → insulation is derived per design,
    // so the toggle + inputs are removed from the row.
    if (spec.key === "sfs_insulation_depth") {
      const applicable = this.sectionRanged();
      if (row.toggleWrap) row.toggleWrap.hidden = applicable && this.matchOn;
      if (applicable) {
        const lbl = document.createElement("label");
        lbl.className = "match-tick";
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = this.matchOn;
        cb.addEventListener("change", () => this.setMatch(cb.checked));
        lbl.append(cb, " Match to profile depth");
        controlsEl.appendChild(lbl);
        if (this.matchOn) {
          row.derived = true;
          const note = document.createElement("span");
          note.className = "derived-note";
          note.textContent = "= profile depth (derived for each design)";
          controlsEl.appendChild(note);
          return;
        }
      }
    }

    if (row.mode === "fixed") {
      if (spec.type === "bool") {
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = Boolean(spec.default);
        row.fixedInput = cb;
        controlsEl.appendChild(cb);
      } else if (spec.key === "sfs_insulation_depth") {
        // 5 mm increments via a stepped number input
        const input = numberInput(spec);
        input.value = spec.default;
        input.addEventListener("change", () => this.onValueChanged(spec.key));
        row.fixedInput = input;
        controlsEl.appendChild(withReset(input, spec.default));
      } else if (spec.type === "categorical" || spec.type === "discrete") {
        const select = document.createElement("select");
        const allowedMax = row.allowedMax ?? Infinity;
        const previous = row.lastFixedValue;
        spec.choices.forEach((choice, i) => {
          if (typeof choice === "number" && choice > allowedMax) return;
          const opt = document.createElement("option");
          opt.value = String(choice);
          opt.textContent = spec.choice_labels ? spec.choice_labels[i] : String(choice);
          select.appendChild(opt);
        });
        const want = previous !== undefined ? String(previous) : String(spec.default);
        if ([...select.options].some((o) => o.value === want)) select.value = want;
        select.addEventListener("change", () => {
          row.lastFixedValue = select.value;
          this.onValueChanged(spec.key);
        });
        row.fixedInput = select;
        controlsEl.appendChild(select);
      } else {
        const input = numberInput(spec);
        if (spec.default !== null && spec.default !== undefined) input.value = spec.default;
        input.addEventListener("change", () => this.onValueChanged(spec.key));
        row.fixedInput = input;
        controlsEl.appendChild(withReset(input, spec.default));
      }
    } else if (spec.key === "section_row") {
      // Depth range (mm) -> set of matching catalogue rows
      const depths = [...this.sectionByRow.values()].map((s) => s.depth_mm);
      const minD = Math.min(...depths);
      const maxD = Math.max(...depths);
      const lo = mmInput(minD, maxD, minD);
      const hi = mmInput(minD, maxD, maxD);
      const sep = document.createElement("span");
      sep.className = "range-sep";
      sep.textContent = "to";
      const hint = document.createElement("span");
      hint.className = "range-hint";
      row.depthLo = lo;
      row.depthHi = hi;
      row.depthHint = hint;
      const update = () => {
        const rows = this.rowsForDepthRange(row);
        hint.textContent = `${rows.length} profile${rows.length === 1 ? "" : "s"} in range`;
        this.updateInsulationChoices();
      };
      lo.addEventListener("change", update);
      hi.addEventListener("change", update);
      controlsEl.append(labelled("depth", withReset(lo, minD)), sep, withReset(hi, maxD), hint);
      update();
    } else if (spec.type === "discrete" && spec.key !== "sfs_insulation_depth") {
      // Range over a discrete set: checkbox multi-select of the choices
      const wrap = document.createElement("div");
      wrap.className = "choice-set";
      const allowedMax = row.allowedMax ?? Infinity;
      row.setInputs = [];
      for (const choice of spec.choices) {
        if (typeof choice === "number" && choice > allowedMax) continue;
        const lbl = document.createElement("label");
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.value = String(choice);
        cb.checked = true;
        row.setInputs.push(cb);
        lbl.append(cb, ` ${choice}`);
        wrap.appendChild(lbl);
      }
      controlsEl.appendChild(wrap);
    } else {
      const lo = numberInput(spec);
      lo.value = spec.lo;
      lo.placeholder = "lo";
      const hi = numberInput(spec);
      hi.value = spec.hi;
      hi.placeholder = "hi";
      const sep = document.createElement("span");
      sep.className = "range-sep";
      sep.textContent = "to";
      row.loInput = lo;
      row.hiInput = hi;
      controlsEl.append(withReset(lo, spec.lo), sep, withReset(hi, spec.hi));
    }
  }

  rowsForDepthRange(row) {
    const lo = Number(row.depthLo?.value);
    const hi = Number(row.depthHi?.value);
    if (!Number.isFinite(lo) || !Number.isFinite(hi)) return [];
    return [...this.sectionByRow.values()]
      .filter((s) => s.depth_mm >= lo && s.depth_mm <= hi)
      .map((s) => s.row);
  }

  /* Insulation cannot be deeper than the stud: cap its inputs live */
  updateInsulationChoices() {
    const ins = this.rows.get("sfs_insulation_depth");
    const sec = this.rows.get("section_row");
    if (!ins || !sec || ins.derived) return;
    let maxDepth = Infinity;
    if (sec.mode === "fixed" && sec.fixedInput) {
      const profile = this.sectionByRow.get(Number(sec.fixedInput.value));
      if (profile) maxDepth = profile.depth_m;
    } else if (sec.mode === "range" && sec.depthLo) {
      const rows = this.rowsForDepthRange(sec);
      if (rows.length) {
        maxDepth = Math.max(...rows.map((r) => this.sectionByRow.get(r).depth_m));
      }
    }
    const cap = Math.min(ins.spec.hi, maxDepth);
    ins.allowedMax = cap;
    for (const input of [ins.fixedInput, ins.loInput, ins.hiInput]) {
      if (!input) continue;
      input.max = cap;
      if (Number(input.value) > cap) input.value = cap;
    }
  }

  /* ---------- facade type & conditional visibility ---------- */

  applyFacadeType(key) {
    this.facadeType = this.registry.facade_types.find((t) => t.key === key);
    const included = new Set(this.facadeType.groups);
    for (const [group, el] of this.groupEls) {
      el.hidden = !included.has(group);
    }
    for (const [paramKey, def] of Object.entries(this.facadeType.overrides || {})) {
      const row = this.rows.get(paramKey);
      if (row && row.mode === "fixed" && row.fixedInput) row.fixedInput.value = def;
    }
    this.refreshConditions();
    this.notifyRanges();
  }

  categoricalState() {
    const state = {};
    for (const [key, row] of this.rows) {
      if (row.spec.type === "categorical" && row.fixedInput) state[key] = row.fixedInput.value;
    }
    return state;
  }

  refreshConditions() {
    const state = this.categoricalState();
    for (const [key, predicate] of Object.entries(CONDITIONS)) {
      const row = this.rows.get(key);
      if (row && row.el) row.el.hidden = !predicate(state);
    }
  }

  onValueChanged(key) {
    const row = this.rows.get(key);
    if (row && row.spec.type === "categorical") {
      this.refreshConditions();
      this.notifyRanges();
    }
    if (key === "section_row") this.updateInsulationChoices();
  }

  /* ---------- visibility & payload ---------- */

  isRowActive(row) {
    const groupVisible = !this.groupEls.get(row.spec.group)?.hidden;
    return groupVisible && !row.el.hidden;
  }

  rangedKeys() {
    return [...this.rows.values()]
      .filter((r) => this.isRowActive(r) && r.mode === "range")
      .map((r) => r.spec.key);
  }

  notifyRanges() {
    for (const [group, el] of this.groupEls) {
      const n = [...this.rows.values()].filter(
        (r) => r.spec.group === group && this.isRowActive(r) && r.mode === "range").length;
      const countEl = el.querySelector(".group-count");
      countEl.textContent = n ? `${n} ranged` : "";
    }
    this.onRangesChanged(this.rangedKeys());
  }

  /* Build the FacadeConfig wire payload. Returns {ok, payload | errors}. */
  getPayload() {
    const values = {};
    let ok = true;
    for (const row of this.rows.values()) {
      this.setError(row, null);
      if (!this.isRowActive(row)) continue;
      if (row.derived) continue;  // matched insulation: derived per design, omit
      const { spec } = row;
      if (row.mode === "fixed") {
        const entry = this.readFixed(row);
        if (entry === undefined) { ok = false; continue; }
        if (entry !== null) values[spec.key] = entry;
      } else {
        const entry = this.readRange(row);
        if (entry === undefined) { ok = false; continue; }
        values[spec.key] = entry;
      }
    }
    // facade_type is chosen via the dedicated picker, not a form row
    values.facade_type = this.facadeType.key;
    // Match flag rides on the insulation row's checkbox (not its own param row)
    if (this.sectionRanged() && this.matchOn) {
      values.match_insulation_to_section = true;
      delete values.sfs_insulation_depth;
    }
    return ok ? { ok, payload: { values } } : { ok };
  }

  readFixed(row) {
    const { spec } = row;
    if (row.derived) return null;  // matched insulation: the worker derives it
    if (spec.type === "bool") {
      const v = row.fixedInput.checked;
      return v === Boolean(spec.default) ? null : v;
    }
    if (spec.type === "categorical") {
      const v = row.fixedInput.value;
      return v === String(spec.default) ? null : v; // omit defaults
    }
    const raw = row.fixedInput.value.trim();
    if (raw === "") {
      if (spec.optional) return null;
      this.setError(row, "A value is required.");
      return undefined;
    }
    const v = Number(raw);
    if (!Number.isFinite(v)) { this.setError(row, "Not a number."); return undefined; }
    if (spec.type === "int" && !Number.isInteger(v)) {
      this.setError(row, "Must be a whole number."); return undefined;
    }
    if (spec.type === "discrete") {
      if (spec.key === "sfs_insulation_depth") {
        if (Math.round(v * 1000) % 5 !== 0) {
          this.setError(row, "Must be in 5 mm steps."); return undefined;
        }
        const cap = Number(row.fixedInput.max);
        if (spec.lo !== null && v < spec.lo) { this.setError(row, `Must be ≥ ${spec.lo}.`); return undefined; }
        if (Number.isFinite(cap) && v > cap) {
          this.setError(row, `Must be ≤ ${cap} (section depth).`); return undefined;
        }
      }
      return v === spec.default ? null : v;
    }
    if (spec.lo !== null && v < spec.lo) { this.setError(row, `Must be ≥ ${spec.lo}.`); return undefined; }
    if (spec.hi !== null && v > spec.hi) { this.setError(row, `Must be ≤ ${spec.hi}.`); return undefined; }
    return v === spec.default ? null : { type: "fixed", value: v };
  }

  readRange(row) {
    const { spec } = row;
    if (spec.key === "section_row") {
      const rows = this.rowsForDepthRange(row);
      if (rows.length === 0) {
        this.setError(row, "No catalogue profile falls in this depth range.");
        return undefined;
      }
      if (rows.length === 1) {
        this.setError(row, "Only one profile matches — this behaves as fixed.");
      }
      return { type: "range", set: rows };
    }
    if (spec.type === "discrete" && row.setInputs) {
      const set = row.setInputs.filter((cb) => cb.checked).map((cb) => Number(cb.value));
      if (set.length === 0) { this.setError(row, "Pick at least one value."); return undefined; }
      if (set.length === 1) this.setError(row, "Only one value picked — this behaves as fixed.");
      return { type: "range", set };
    }
    const lo = Number(row.loInput.value);
    const hi = Number(row.hiInput.value);
    if (!Number.isFinite(lo) || !Number.isFinite(hi)) {
      this.setError(row, "Both bounds must be numbers."); return undefined;
    }
    if (lo > hi) { this.setError(row, "lo must be ≤ hi."); return undefined; }
    if (spec.lo !== null && lo < spec.lo) { this.setError(row, `lo must be ≥ ${spec.lo}.`); return undefined; }
    if (spec.hi !== null && hi > spec.hi) { this.setError(row, `hi must be ≤ ${spec.hi}.`); return undefined; }
    const capHi = Number(row.hiInput.max);
    if (Number.isFinite(capHi) && hi > capHi) {
      this.setError(row, `hi must be ≤ ${capHi} (section depth).`); return undefined;
    }
    return { type: "range", lo, hi };
  }

  setError(row, message) {
    row.errorEl.textContent = message || "";
    row.errorEl.hidden = !message;
    row.el.classList.toggle("invalid", Boolean(message) &&
      !String(message).includes("behaves as fixed"));
  }

  /* ---------- bulk operations ---------- */

  reset() {
    this.matchOn = true;
    for (const row of this.rows.values()) {
      row.lastFixedValue = undefined;
      row.allowedMax = undefined;
      if (row.spec.rangeable && row.mode !== "fixed") this.setMode(row, "fixed");
      else this.renderControls(row);
      this.setError(row, null);
    }
    if (this.facadeTypeSelect) {
      this.facadeTypeSelect.value = this.registry.facade_types[0].key;
      this.applyFacadeType(this.facadeTypeSelect.value);
    }
    this.refreshConditions();
    this.updateInsulationChoices();
    this.notifyRanges();
  }

  /* Write a design's values into the form, all as fixed. */
  loadDesign(values) {
    // Designs from the GA carry an explicit insulation depth and a cleared
    // match flag — honour it so the loaded design is self-consistent.
    if ("match_insulation_to_section" in values) {
      this.matchOn = Boolean(values.match_insulation_to_section);
    }
    for (const [key, value] of Object.entries(values)) {
      const row = this.rows.get(key);
      if (!row) continue;  // match_insulation_to_section has no row
      if (row.spec.rangeable && row.mode !== "fixed") this.setMode(row, "fixed");
      if (row.spec.type === "bool" && row.fixedInput) {
        row.fixedInput.checked = Boolean(value);
      } else if (row.fixedInput) {
        row.fixedInput.value = value;
        row.lastFixedValue = String(value);
      }
    }
    this.refreshConditions();
    this.updateInsulationChoices();
    this.notifyRanges();
  }
}

/* ---------- helpers ---------- */

/* Wrap an input with a grey circular reset button restoring its default */
export function withReset(input, defaultValue) {
  const wrap = document.createElement("span");
  wrap.className = "input-reset";
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "reset-btn";
  btn.title = "Reset to default";
  btn.textContent = "↺";
  btn.addEventListener("click", () => {
    input.value = defaultValue ?? "";
    input.dispatchEvent(new Event("change"));
  });
  wrap.append(input, btn);
  return wrap;
}

function numberInput(spec) {
  const input = document.createElement("input");
  input.type = "number";
  if (spec.type === "int") input.step = "1";
  else if (spec.key === "sfs_insulation_depth") input.step = "0.005";  // 5 mm
  else input.step = "any";
  if (spec.lo !== null) input.min = spec.lo;
  if (spec.hi !== null) input.max = spec.hi;
  return input;
}

function mmInput(min, max, value) {
  const input = document.createElement("input");
  input.type = "number";
  input.step = "1";
  input.min = min;
  input.max = max;
  input.value = value;
  return input;
}

function labelled(text, input) {
  const span = document.createElement("span");
  span.className = "inline-label";
  span.append(`${text} `, input);
  return span;
}

function formatDefault(sectionByRow, spec) {
  if (spec.default === null || spec.default === undefined) return "—";
  if (spec.key === "section_row") {
    return sectionByRow.get(Number(spec.default))?.label || String(spec.default);
  }
  return String(spec.default);
}
