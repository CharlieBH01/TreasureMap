/* Entry module: bootstraps the form from the registry and wires the
   calculate -> (optimise prompt -> job -> results) flow. */

import { getParameters, configure } from "./api.js";
import { ConfiguratorForm, withReset } from "./form.js";
import { runOptimisation } from "./jobs.js";
import { renderCalculatedCard, renderOptimisationResults } from "./results.js";

const TARGET_META = {
  U_total: "U-value (W/m²K)",
  I_Util: "Structural utilisation",
  EC: "Embodied carbon (kgCO2e/m²)",
};

const el = (id) => document.getElementById(id);

function showToast(message, isError = false) {
  const toast = document.createElement("div");
  toast.className = `toast${isError ? " error" : ""}`;
  toast.textContent = message;
  el("toast-container").appendChild(toast);
  setTimeout(() => toast.remove(), 6000);
}

async function init() {
  const { status, body: registry } = await getParameters().catch(() => ({ status: 0 }));
  if (status !== 200) {
    el("loading-note").textContent = "Could not load the parameter registry — is the server running?";
    return;
  }

  // The facade-type selector is rendered by the form itself, at the top of
  // the General information section
  const form = new ConfiguratorForm(registry, el("form-area"), {
    onRangesChanged(rangedKeys) {
      const badge = el("range-badge");
      badge.hidden = rangedKeys.length === 0;
      badge.textContent = `${rangedKeys.length} parameter${rangedKeys.length === 1 ? "" : "s"} set as range`;
    },
  });

  // What's currently shown in the results area, so target edits know what to
  // refresh live. lastCalcValues = the values payload behind the calc card.
  let resultsMode = null;   // "calc" | "ga" | null
  let lastCalcValues = null;
  let reevaluating = false;

  el("btn-reset").addEventListener("click", () => {
    form.reset();
    resultsMode = null;
    lastCalcValues = null;
    el("results-area").hidden = true;
    el("results-area").innerHTML = "";
  });

  // Targets card: the limits designs are judged against, editable by the user
  const targetInputs = {};
  const grid = el("targets-grid");
  for (const [key, defaultValue] of Object.entries(registry.targets)) {
    const label = document.createElement("label");
    label.textContent = TARGET_META[key] || key;
    const input = document.createElement("input");
    input.type = "number";
    input.step = "any";
    input.min = "0";
    input.value = defaultValue;
    input.addEventListener("change", reevaluateCalc);
    targetInputs[key] = input;
    label.appendChild(withReset(input, defaultValue));
    grid.appendChild(label);
  }

  function getTargets() {
    const targets = {};
    for (const [key, input] of Object.entries(targetInputs)) {
      const v = Number(input.value);
      if (Number.isFinite(v) && v > 0) targets[key] = v;
    }
    return targets;
  }

  // Live target update: re-evaluate the single-design card against the new
  // targets (GA results are left until the next run — by design).
  async function reevaluateCalc() {
    if (resultsMode !== "calc" || !lastCalcValues || reevaluating) return;
    reevaluating = true;
    try {
      const { status, body } = await configure({ values: lastCalcValues, targets: getTargets() });
      if (status === 200 && body.status === "calculated") {
        const area = el("results-area");
        area.innerHTML = "";
        renderCalculatedCard(area, body);
      }
    } finally {
      reevaluating = false;
    }
  }

  el("loading-note").hidden = true;
  el("form-area").hidden = false;
  el("action-bar").hidden = false;
  el("targets-area").hidden = false;

  /* ----- calculate flow ----- */

  el("btn-calculate").addEventListener("click", async () => {
    const built = form.getPayload();
    if (!built.ok) {
      showToast("Fix the highlighted inputs first.", true);
      return;
    }
    const btn = el("btn-calculate");
    btn.disabled = true;
    try {
      const { status, body } = await configure({ ...built.payload, targets: getTargets() });
      if (status !== 200) {
        showToast(body?.detail || "Calculation failed.", true);
        return;
      }
      if (body.status === "calculated") {
        const area = el("results-area");
        area.hidden = false;
        area.innerHTML = "";
        renderCalculatedCard(area, body);
        resultsMode = "calc";
        lastCalcValues = built.payload.values;
        area.scrollIntoView({ behavior: "smooth", block: "start" });
      } else if (body.status === "optimisation_required") {
        openOptimiseDialog(body, built.payload);
      }
    } finally {
      btn.disabled = false;
    }
  });

  /* ----- optimisation dialog + job flow ----- */

  const dialog = el("optimise-dialog");

  function openOptimiseDialog(decision, payload) {
    el("dialog-message").textContent = decision.message;
    const list = el("dialog-ranged-list");
    list.innerHTML = "";
    for (const p of decision.ranged_parameters) {
      const li = document.createElement("li");
      li.textContent = p.units && p.units !== "-" ? `${p.label} (${p.units})` : p.label;
      list.appendChild(li);
    }
    dialog.returnValue = "";
    setGaMode("auto");
    dialog.showModal();

    el("dialog-confirm").onclick = () => {
      dialog.close();
      const isAuto = dialog.querySelector('input[name="ga-mode"]:checked').value === "auto";
      // Auto mode omits pop_size/n_gen so the backend picks exhaustive (small,
      // bounded spaces) or an auto-sized GA. log_every/seed are safe to keep —
      // they don't pin the strategy. Manual mode pins the GA explicitly.
      const ga = isAuto
        ? {
            log_every: Number(el("ga-log-every").value) || 5,
            seed: Number(el("ga-seed").value) || 42,
          }
        : {
            n_gen: Number(el("ga-n-gen").value) || 100,
            pop_size: Number(el("ga-pop-size").value) || 48,
            log_every: Number(el("ga-log-every").value) || 5,
            seed: Number(el("ga-seed").value) || 42,
          };
      startJob({ ...payload, ga, targets: getTargets() });
    };
    el("dialog-cancel").onclick = () => dialog.close();
  }

  // Toggle the manual GA fields with the auto/manual radio.
  function setGaMode(mode) {
    const radio = dialog.querySelector(`input[name="ga-mode"][value="${mode}"]`);
    if (radio) radio.checked = true;
    el("ga-settings").disabled = mode !== "manual";
  }
  dialog.querySelectorAll('input[name="ga-mode"]').forEach((r) =>
    r.addEventListener("change", () => setGaMode(r.value)));

  el("ga-preset-quick").addEventListener("click", () => {
    setGaMode("manual");
    el("ga-n-gen").value = 20;
    el("ga-pop-size").value = 16;
    el("ga-log-every").value = 2;
  });

  function startJob(payload) {
    resultsMode = "ga";   // target edits no longer refresh the calc card
    const area = el("results-area");
    area.hidden = false;
    area.innerHTML = `
      <div class="card progress-card">
        <h2>Optimising…</h2>
        <div class="progress-wrap">
          <div class="progress-track"><div class="progress-fill"></div></div>
          <div class="progress-text">Starting…</div>
          <div><button type="button" class="ghost" id="btn-cancel-job">Cancel run</button></div>
        </div>
      </div>`;
    area.scrollIntoView({ behavior: "smooth", block: "start" });

    const controller = runOptimisation(payload, {
      onStarted(jobId) {
        area.querySelector(".progress-text").textContent = `Job ${jobId} started…`;
      },
      onProgress(progress, status) {
        const fill = area.querySelector(".progress-fill");
        const text = area.querySelector(".progress-text");
        if (!fill) return;
        fill.style.width = `${progress.percent || 0}%`;
        const front = progress.front_size != null ? ` — front size ${progress.front_size}` : "";
        text.textContent = progress.n_gen
          ? `Generation ${progress.gen} / ${progress.n_gen}${front}${status === "running" ? "" : ` (${status})`}`
          : "Waiting for first generation…";
      },
      onFinished(jobBody) {
        if (jobBody.status === "failed") {
          area.innerHTML = `<div class="banner error">Optimisation failed: ${jobBody.error}</div>`;
          return;
        }
        renderOptimisationResults(area, jobBody, {
          showToast,
          getTargets,
          onLoadDesign(values) {
            form.loadDesign(values);
            window.scrollTo({ top: 0, behavior: "smooth" });
            showToast("Design loaded into the form as fixed values.");
          },
        });
      },
      onError(message) {
        showToast(message, true);
      },
    });

    area.querySelector("#btn-cancel-job").addEventListener("click", () => {
      controller.cancel();
      showToast("Cancel requested — finishing the current generation…");
    });
  }
}

init();
