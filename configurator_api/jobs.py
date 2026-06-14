"""In-memory background-job manager for GA optimisation runs.

Deliberately simple, web-tier only:
- One job at a time. GA.run mutates module globals, seeds `random` and writes
  log files, so concurrent runs in one process would clash; start_job raises
  JobBusy while a job is queued/running.
- Jobs live in a process dict and do NOT survive a server restart. The per-job
  log files in ga_runs/ do persist and stay readable via /api/results/?job=.
- The worker thread is a daemon: Ctrl+C during a run may briefly orphan the
  GA's process-pool workers — acceptable for a dev tool.
"""
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

from configurator.config import FacadeConfig
from configurator.service import optimise_facade

GA_RUNS_DIR = "ga_runs"
MAX_JOBS = 20

ACTIVE_STATUSES = ("queued", "running")
FINISHED_STATUSES = ("done", "failed", "cancelled")


class JobBusy(Exception):
    def __init__(self, running_job: "Job"):
        super().__init__(f"Job {running_job.id} is already {running_job.status}")
        self.running_job = running_job


@dataclass
class Job:
    id: str
    status: str = "queued"
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    progress: dict = field(default_factory=lambda: {"gen": 0, "n_gen": None, "front_size": None})
    result: Optional[dict] = None
    error: Optional[str] = None
    log_path: str = ""
    cancel_event: threading.Event = field(default_factory=threading.Event)


_JOBS: dict[str, Job] = {}
_LOCK = threading.Lock()


def start_job(config: FacadeConfig) -> Job:
    """Start a GA run in a background thread. Raises JobBusy if one is active."""
    with _LOCK:
        for job in _JOBS.values():
            if job.status in ACTIVE_STATUSES:
                raise JobBusy(job)
        _evict_old_jobs()
        job_id = uuid.uuid4().hex[:12]
        os.makedirs(GA_RUNS_DIR, exist_ok=True)
        job = Job(id=job_id, log_path=os.path.join(GA_RUNS_DIR, f"{job_id}.csv"))
        _JOBS[job_id] = job
    thread = threading.Thread(target=_run_job, args=(job, config), daemon=True)
    thread.start()
    return job


def _run_job(job: Job, config: FacadeConfig) -> None:
    job.status = "running"
    job.started_at = time.time()

    def progress(gen, n_gen, front_size):
        job.progress = {"gen": gen, "n_gen": n_gen, "front_size": front_size}

    def should_stop():
        return job.cancel_event.is_set()

    try:
        result = optimise_facade(config, log_path=job.log_path,
                                 progress=progress, should_stop=should_stop)
        job.result = result
        job.status = "cancelled" if job.cancel_event.is_set() else "done"
    except Exception as exc:
        job.error = str(exc)
        job.status = "failed"
    finally:
        job.finished_at = time.time()


def get_job(job_id: str) -> Optional[Job]:
    return _JOBS.get(job_id)


def cancel_job(job: Job) -> bool:
    """Request a graceful stop. Returns False if the job already finished."""
    if job.status in FINISHED_STATUSES:
        return False
    job.cancel_event.set()
    return True


def _evict_old_jobs() -> None:
    """Keep the registry bounded; caller holds _LOCK."""
    finished = sorted(
        (j for j in _JOBS.values() if j.status in FINISHED_STATUSES),
        key=lambda j: j.created_at,
    )
    while len(_JOBS) >= MAX_JOBS and finished:
        del _JOBS[finished.pop(0).id]


def job_to_json(job: Job, include_result: bool = True) -> dict:
    n_gen = job.progress.get("n_gen")
    gen = job.progress.get("gen", 0)
    payload = {
        "job_id": job.id,
        "status": job.status,
        "progress": {
            **job.progress,
            "percent": round(100.0 * gen / n_gen, 1) if n_gen else 0.0,
        },
        "error": job.error,
    }
    if include_result and job.result is not None:
        payload["result"] = job.result
    return payload
