"""HTTP endpoints for the facade configurator.

POST bodies use the FacadeConfig JSON wire format:

    { "values": { "sfs_spacing_hor": {"type": "fixed", "value": 0.3},
                  "section_row":     {"type": "range", "set": [14, 15, 16, 17]} },
      "ga": {"n_gen": 100, "pop_size": 48} }

Parameters omitted from "values" use their registry defaults (all fixed), so
an empty body evaluates the default facade.

Optimisation runs as a background job: POST /api/optimise/ returns a job id
immediately (202); poll GET /api/jobs/<id>/ for progress and the result.
"""
import csv
import json
import os
import re

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from configurator.parameters import ConfigError
from configurator.service import configure_facade
from configurator_api import jobs
from configurator_api.serializers import config_from_request, full_registry_to_json

GA_LOG_PATH = "ga_log.csv"
_JOB_ID_RE = re.compile(r"^[0-9a-f]{1,32}$")  # guards ?job= against path traversal


@require_GET
def parameters(request):
    """Facade types, parameter groups and the full parameter registry — the
    frontend builds its form from this."""
    return JsonResponse(full_registry_to_json())


@require_POST
def configure(request):
    """All parameters fixed -> facade characteristics. Any parameter ranged ->
    {"status": "optimisation_required", ...} so the frontend can ask the user
    whether to optimise (then POST the same config to /api/optimise/)."""
    try:
        config = config_from_request(request)
    except ConfigError as exc:
        return JsonResponse({"status": "error", "detail": str(exc)}, status=400)
    return JsonResponse(configure_facade(config))


@require_POST
def optimise(request):
    """Start a GA run over the ranged parameters as a background job.
    202 + job_id on success; 409 + the running job's id if one is active."""
    try:
        config = config_from_request(request)
    except ConfigError as exc:
        return JsonResponse({"status": "error", "detail": str(exc)}, status=400)
    if config.is_all_fixed():
        return JsonResponse(
            {"status": "error",
             "detail": "No ranged parameters — use /api/configure/ instead."},
            status=400,
        )
    try:
        job = jobs.start_job(config)
    except jobs.JobBusy as exc:
        return JsonResponse(
            {"status": "busy", "job_id": exc.running_job.id,
             "detail": "An optimisation is already running."},
            status=409,
        )
    return JsonResponse({"status": "started", "job_id": job.id}, status=202)


@require_GET
def job_status(request, job_id):
    """Progress (and, once finished, the result) of an optimisation job."""
    job = jobs.get_job(job_id)
    if job is None:
        return JsonResponse(
            {"status": "error", "detail": f"Unknown job '{job_id}' — the server "
             "may have restarted. Saved runs remain at /api/results/?job=<id>."},
            status=404,
        )
    return JsonResponse(jobs.job_to_json(job))


@require_POST
def job_cancel(request, job_id):
    """Request a graceful stop; the job finishes its current generation and
    returns the partial Pareto front."""
    job = jobs.get_job(job_id)
    if job is None:
        return JsonResponse({"status": "error", "detail": f"Unknown job '{job_id}'."},
                            status=404)
    if not jobs.cancel_job(job):
        return JsonResponse(
            {"status": "error", "detail": f"Job already {job.status}."}, status=409)
    return JsonResponse({"status": "cancelling", "job_id": job.id}, status=202)


@require_GET
def results(request):
    """Pareto data from a GA log: the final logged generation's rows.
    ?job=<id> reads that job's log in ga_runs/; without it, the CLI ga_log.csv.
    Returns all ranks (the frontend uses rank>1 rows as the dominated cloud)."""
    job_id = request.GET.get("job")
    if job_id is not None:
        if not _JOB_ID_RE.match(job_id):
            return JsonResponse({"status": "error", "detail": "Invalid job id."},
                                status=400)
        log_path = os.path.join(jobs.GA_RUNS_DIR, f"{job_id}.csv")
    else:
        log_path = GA_LOG_PATH
    meta_path = os.path.splitext(log_path)[0] + ".meta.json"
    if not (os.path.exists(log_path) and os.path.exists(meta_path)):
        return JsonResponse(
            {"status": "error", "detail": "No optimisation log found — run /api/optimise/ first."},
            status=404,
        )
    return JsonResponse(_read_pareto_log(log_path, meta_path))


def _read_pareto_log(log_path: str, meta_path: str) -> dict:
    """Final-generation rows from a GA log, penalty rows excluded."""
    with open(meta_path) as f:
        meta = json.load(f)
    with open(log_path, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return {"status": "results", "generation": None, "meta": meta, "designs": []}
    last_gen = rows[-1]["gen"]
    designs = []
    for row in rows:
        if row["gen"] != last_gen:
            continue
        objectives = {k: float(row[k]) for k in meta["objectives"]}
        if any(v >= 1e5 for v in objectives.values()):
            continue  # penalty-sentinel (infeasible) design
        designs.append({
            "rank": int(row["rank"]),
            "variables": {k: float(row[k]) for k in meta["variables"]},
            "objectives": objectives,
        })
    return {
        "status": "results",
        "generation": int(last_gen),
        "meta": meta,
        "designs": designs,
    }
