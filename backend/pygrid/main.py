import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .config import DATA_DIR
from .db import SessionLocal, init_db
from .engine import aggregate, partition_file
from .models import Job, JobResult, Task, TaskResult
from .queue import active_workers, client, enqueue, heartbeat
from .schemas import Heartbeat, JobCreate, TaskResultMessage

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pygrid")
app = FastAPI(title="PyGrid Coordinator", version="1.0.0")
monitor_started = False

def utcnow():
    return datetime.now(timezone.utc)

@app.on_event("startup")
def startup():
    global monitor_started
    init_db()
    if not monitor_started:
        threading.Thread(target=monitor_workers, daemon=True).start()
        monitor_started = True

def monitor_workers():
    while True:
        try:
            with SessionLocal() as db:
                dead = db.scalars(select(Task).where(Task.status == "RUNNING")).all()
                live_ids = {w["worker_id"] for w in active_workers()}
                for task in dead:
                    if task.assigned_worker_id and task.assigned_worker_id not in live_ids:
                        retry_or_fail(db, task, "Worker heartbeat expired")
                db.commit()
        except Exception:
            log.exception("Heartbeat monitor failed")
        time.sleep(2)

def retry_or_fail(db, task: Task, reason: str):
    task.last_error = reason
    task.assigned_worker_id = None
    if task.attempt_count < task.max_attempts:
        task.status = "PENDING"
        db.flush()
        enqueue(str(task.id))
        log.warning("Retry queued task=%s attempt=%s", task.id, task.attempt_count + 1)
    else:
        task.status = "FAILED"
        job = db.get(Job, task.job_id)
        job.status = "FAILED"
        job.error_message = f"Task {task.id} exhausted retries: {reason}"

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/jobs", status_code=202)
def create_job(request: JobCreate):
    if Path(request.input_file).name != request.input_file:
        raise HTTPException(400, "Only an input file name is accepted")
    source = DATA_DIR / "inputs" / request.input_file
    if not source.is_file():
        raise HTTPException(404, "Input file not found in shared inputs directory")
    job_id = uuid.uuid4()
    partition_dir = DATA_DIR / "partitions" / str(job_id)
    try:
        parts = partition_file(source, partition_dir, request.partitions)
    except (OSError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    with SessionLocal() as db:
        job = Job(id=job_id, input_path=str(source), partition_count=len(parts), status="RUNNING", started_at=utcnow())
        db.add(job)
        db.flush()
        tasks = [Task(job_id=job_id, partition_id=i, max_attempts=3) for i in range(len(parts))]
        db.add_all(tasks)
        db.flush()
        task_ids = [str(task.id) for task in tasks]
        db.commit()
    for task_id in task_ids:
        enqueue(task_id)
    log.info("Created job=%s partitions=%s", job_id, len(parts))
    return {"job_id": str(job_id), "status": "RUNNING"}

@app.get("/api/jobs")
def list_jobs():
    with SessionLocal() as db:
        jobs = db.scalars(select(Job).order_by(Job.created_at.desc()).limit(30)).all()
        return [{"id": str(j.id), "status": j.status, "created_at": j.created_at, "partition_count": j.partition_count} for j in jobs]

@app.get("/api/jobs/{job_id}")
def get_job(job_id: uuid.UUID):
    with SessionLocal() as db:
        job = db.get(Job, job_id)
        if not job:
            raise HTTPException(404, "Job not found")
        tasks = db.scalars(select(Task).where(Task.job_id == job_id)).all()
        completed = sum(t.status == "COMPLETED" for t in tasks)
        return {"id": str(job.id), "status": job.status, "operation": job.operation,
                "created_at": job.created_at, "started_at": job.started_at, "completed_at": job.completed_at,
                "partition_count": job.partition_count, "completed_tasks": completed,
                "total_tasks": len(tasks), "error_message": job.error_message}

@app.get("/api/jobs/{job_id}/tasks")
def get_tasks(job_id: uuid.UUID):
    with SessionLocal() as db:
        if not db.get(Job, job_id):
            raise HTTPException(404, "Job not found")
        tasks = db.scalars(select(Task).where(Task.job_id == job_id).order_by(Task.partition_id)).all()
        return [{"id": str(t.id), "partition_id": t.partition_id, "status": t.status,
                 "assigned_worker_id": t.assigned_worker_id, "attempt_count": t.attempt_count,
                 "last_error": t.last_error} for t in tasks]

@app.get("/api/jobs/{job_id}/result")
def get_result(job_id: uuid.UUID):
    with SessionLocal() as db:
        result = db.get(JobResult, job_id)
        if not result:
            job = db.get(Job, job_id)
            if not job:
                raise HTTPException(404, "Job not found")
            raise HTTPException(409, "Result is not ready")
        return {"result": result.result, "total_words": result.total_words, "unique_words": result.unique_words}

@app.get("/api/workers")
def get_workers():
    live = active_workers()
    return [{"worker_id": w["worker_id"], "status": "ACTIVE", "current_task_id": w["current_task_id"]} for w in live]

@app.get("/api/tasks/{task_id}/assignment")
def assignment(task_id: uuid.UUID, worker_id: str):
    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if not task or task.status != "PENDING":
            raise HTTPException(409, "Task is no longer pending")
        job = db.get(Job, task.job_id)
        task.status = "RUNNING"
        task.assigned_worker_id = worker_id
        task.attempt_count += 1
        task.started_at = utcnow()
        db.commit()
        path = DATA_DIR / "partitions" / str(job.id) / f"part-{task.partition_id}.txt"
        return {"protocol_version": 1, "message_type": "TASK_ASSIGNMENT", "task_id": str(task.id),
                "job_id": str(job.id), "partition_id": task.partition_id,
                "attempt_number": task.attempt_count, "operation": job.operation, "partition_path": str(path)}

@app.post("/api/workers/heartbeat")
def worker_heartbeat(message: Heartbeat):
    heartbeat(message.worker_id, message.current_task_id)
    return {"status": "ok"}

@app.post("/api/tasks/result")
def task_result(message: TaskResultMessage):
    if message.protocol_version != 1 or message.message_type != "TASK_RESULT" or message.status != "COMPLETED":
        raise HTTPException(400, "Unsupported protocol message")
    with SessionLocal() as db:
        task = db.get(Task, uuid.UUID(message.task_id))
        if not task:
            raise HTTPException(404, "Task not found")
        if task.status != "RUNNING" or task.attempt_count != message.attempt_number or task.assigned_worker_id not in (None, message.worker_id):
            return {"accepted": False, "reason": "Stale or duplicate attempt"}
        # First valid result for this task wins. The unique key also guards duplicate delivery.
        existing = db.scalar(select(TaskResult).where(TaskResult.task_id == task.id))
        if existing:
            return {"accepted": False, "reason": "Result already committed"}
        db.add(TaskResult(task_id=task.id, attempt_number=message.attempt_number,
                          worker_id=message.worker_id, partial_result=message.result))
        task.status = "COMPLETED"
        task.assigned_worker_id = message.worker_id
        task.completed_at = utcnow()
        db.flush()
        all_tasks = db.scalars(select(Task).where(Task.job_id == task.job_id)).all()
        if all(t.status == "COMPLETED" for t in all_tasks):
            parts = db.scalars(select(TaskResult).join(Task, TaskResult.task_id == Task.id).where(Task.job_id == task.job_id)).all()
            merged = aggregate([p.partial_result for p in parts])
            db.add(JobResult(job_id=task.job_id, result=merged, total_words=sum(merged.values()), unique_words=len(merged)))
            job = db.get(Job, task.job_id)
            job.status = "COMPLETED"
            job.completed_at = utcnow()
            log.info("Completed job=%s words=%s", job.id, sum(merged.values()))
        db.commit()
    return {"accepted": True}

@app.post("/api/tasks/{task_id}/failed")
def task_failed(task_id: uuid.UUID, payload: dict):
    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if not task:
            raise HTTPException(404, "Task not found")
        if task.status == "RUNNING":
            retry_or_fail(db, task, str(payload.get("error", "Worker execution failed")))
            db.commit()
    return {"status": "recorded"}
