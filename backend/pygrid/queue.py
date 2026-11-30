import json
import redis
from .config import REDIS_URL

client = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_timeout=5)

def enqueue(task_id: str) -> None:
    client.rpush("pygrid:tasks:queue", task_id)

def heartbeat(worker_id: str, current_task_id: str | None) -> None:
    key = f"pygrid:worker:{worker_id}:heartbeat"
    client.set(key, json.dumps({"worker_id": worker_id, "current_task_id": current_task_id}), ex=10)
    client.sadd("pygrid:workers:active", worker_id)

def active_workers() -> list[dict]:
    result = []
    for worker_id in client.smembers("pygrid:workers:active"):
        raw = client.get(f"pygrid:worker:{worker_id}:heartbeat")
        if raw:
            result.append(json.loads(raw))
        else:
            client.srem("pygrid:workers:active", worker_id)
    return result

def pop_task(timeout: int = 3) -> str | None:
    item = client.blpop("pygrid:tasks:queue", timeout=timeout)
    return item[1] if item else None
