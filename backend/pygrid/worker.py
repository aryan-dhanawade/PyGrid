import logging
import os
import threading
import time
from pathlib import Path
import httpx
from .engine import count_words
from .queue import heartbeat, pop_task

API_URL = os.getenv("API_URL", "http://api:8000")
WORKER_ID = os.getenv("WORKER_ID", "worker-local")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pygrid.worker")

def heartbeat_loop(state: dict) -> None:
    with httpx.Client(timeout=5) as http:
        while not state["stop"]:
            try:
                current = state["current"]
                heartbeat(WORKER_ID, current)
                http.post(f"{API_URL}/api/workers/heartbeat",
                          json={"worker_id": WORKER_ID, "current_task_id": current}).raise_for_status()
            except Exception:
                log.exception("Heartbeat failed")
            time.sleep(3)

def run():
    state = {"current": None, "stop": False}
    thread = threading.Thread(target=heartbeat_loop, args=(state,), daemon=True)
    thread.start()
    with httpx.Client(timeout=15) as http:
        while True:
            try:
                task_id = pop_task(3)
                if not task_id:
                    continue
                state["current"] = task_id
                assignment = http.get(
                    f"{API_URL}/api/tasks/{task_id}/assignment",
                    params={"worker_id": WORKER_ID},
                )
                if assignment.status_code == 409:
                    state["current"] = None
                    continue
                assignment.raise_for_status()
                task = assignment.json()
                delay = float(os.getenv("TASK_DELAY_SECONDS", "0"))

                if delay > 0:
                    log.info("Simulating processing delay: %s seconds", delay)
                    time.sleep(delay)

                start = time.perf_counter()
                result = count_words(Path(task["partition_path"]).read_text(encoding="utf-8"))
                duration = int((time.perf_counter() - start) * 1000)
                payload = {"protocol_version": 1, "message_type": "TASK_RESULT", "task_id": task_id,
                           "worker_id": WORKER_ID, "attempt_number": task["attempt_number"],
                           "status": "COMPLETED", "result": result, "duration_ms": duration}
                http.post(f"{API_URL}/api/tasks/result", json=payload).raise_for_status()
                log.info("worker=%s completed task=%s attempt=%s", WORKER_ID, task_id, task["attempt_number"])
                state["current"] = None
            except Exception as exc:
                log.exception("Worker loop error")
                if state["current"]:
                    try:
                        http.post(f"{API_URL}/api/tasks/{state['current']}/failed", json={"error": str(exc)})
                    except Exception:
                        pass
                    state["current"] = None
                time.sleep(2)

if __name__ == "__main__":
    run()
