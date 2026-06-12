"""HTTP endpoints for the facade configurator.

POST bodies use the FacadeConfig JSON wire format:

    { "values": { "sfs_spacing_hor": {"type": "fixed", "value": 0.3},
                  "section_row":     {"type": "range", "lo": 1, "hi": 25} },
      "ga": {"n_gen": 100, "pop_size": 48} }

Parameters omitted from "values" use their registry defaults (all fixed), so
an empty body evaluates the default facade.
"""
import csv
import json
import os

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from configurator.parameters import ConfigError
from configurator.service import configure_facade, optimise_facade
from configurator_api.serializers import config_from_request, registry_to_json

GA_LOG_PATH = "ga_log.csv"


@require_GET
def parameters(request):
    """The full parameter registry — the frontend builds its form from this."""
    return JsonResponse({"parameters": registry_to_json()})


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
    """Run the GA over the ranged parameters. Synchronous: the response waits
    for the run to finish, so send a small ga.n_gen / ga.pop_size from the
    frontend. (Background jobs + polling are the planned next step.)"""
    try:
        config = config_from_request(request)
    except ConfigError as exc:
        return JsonResponse({"status": "error", "detail": str(exc)}, status=400)
    try:
        return JsonResponse(optimise_facade(config, log_path=GA_LOG_PATH))
    except ValueError as exc:
        return JsonResponse({"status": "error", "detail": str(exc)}, status=400)


@require_GET
def results(request):
    """Latest GA run: meta sidecar + the final generation's Pareto-rank-1 rows
    from ga_log.csv (feasible designs only)."""
    meta_path = os.path.splitext(GA_LOG_PATH)[0] + ".meta.json"
    if not (os.path.exists(GA_LOG_PATH) and os.path.exists(meta_path)):
        return JsonResponse(
            {"status": "error", "detail": "No optimisation results found — run /api/optimise/ first."},
            status=404,
        )
    with open(meta_path) as f:
        meta = json.load(f)
    with open(GA_LOG_PATH, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return JsonResponse({"status": "error", "detail": "GA log is empty."}, status=404)
    last_gen = rows[-1]["gen"]
    pareto = []
    for row in rows:
        if row["gen"] != last_gen or row["rank"] != "1":
            continue
        objectives = {k: float(row[k]) for k in meta["objectives"]}
        if any(v >= 1e5 for v in objectives.values()):
            continue  # penalty-sentinel (infeasible) design
        pareto.append({
            "variables": {k: float(row[k]) for k in meta["variables"]},
            "objectives": objectives,
        })
    return JsonResponse({
        "status": "results",
        "generation": int(last_gen),
        "meta": meta,
        "pareto": pareto,
    })
