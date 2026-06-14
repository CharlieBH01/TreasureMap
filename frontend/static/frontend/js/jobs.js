/* Optimisation job lifecycle: start, poll with backoff, cancel. */

import { optimise, getJob, cancelJob } from "./api.js";

const BASE_INTERVAL_MS = 1000;
const MAX_INTERVAL_MS = 5000;
const MAX_CONSECUTIVE_FAILURES = 5;

/* Start a job and poll it to completion.
   hooks: onStarted(jobId), onProgress(progress), onFinished(jobBody),
          onError(message). Returns a controller with cancel(). */
export function runOptimisation(payload, hooks) {
  const controller = { jobId: null, stopped: false, cancel: () => {} };

  (async () => {
    const { status, body } = await optimise(payload).catch(() => ({ status: 0, body: null }));
    if (status === 409) {
      controller.jobId = body.job_id;
      hooks.onError(`An optimisation is already running (job ${body.job_id}) — attaching to it.`);
    } else if (status !== 202) {
      hooks.onError(body?.detail || "Failed to start the optimisation.");
      return;
    } else {
      controller.jobId = body.job_id;
    }
    hooks.onStarted(controller.jobId);
    controller.cancel = async () => {
      await cancelJob(controller.jobId).catch(() => {});
    };
    poll(controller, hooks);
  })();

  return controller;
}

async function poll(controller, hooks) {
  let interval = BASE_INTERVAL_MS;
  let failures = 0;

  const tick = async () => {
    if (controller.stopped) return;
    let response;
    try {
      response = await getJob(controller.jobId);
    } catch {
      response = null;
    }
    if (response === null) {
      failures += 1;
      interval = Math.min(interval * 1.5, MAX_INTERVAL_MS);
      if (failures >= MAX_CONSECUTIVE_FAILURES) {
        hooks.onError("Lost contact with the server — stopped watching the job.");
        return;
      }
      setTimeout(tick, interval);
      return;
    }
    failures = 0;
    interval = BASE_INTERVAL_MS;

    if (response.status === 404) {
      hooks.onError("The job is no longer known — the server may have restarted.");
      return;
    }
    const job = response.body;
    hooks.onProgress(job.progress, job.status);
    if (["done", "cancelled", "failed"].includes(job.status)) {
      hooks.onFinished(job);
      return;
    }
    setTimeout(tick, interval);
  };

  setTimeout(tick, interval);
}
