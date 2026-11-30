from datetime import datetime
from pydantic import BaseModel, Field

class JobCreate(BaseModel):
    input_file: str = Field(min_length=1, max_length=120)
    partitions: int = Field(default=4, ge=1, le=128)

class Heartbeat(BaseModel):
    worker_id: str
    current_task_id: str | None = None

class TaskResultMessage(BaseModel):
    protocol_version: int = 1
    message_type: str = "TASK_RESULT"
    task_id: str
    worker_id: str
    attempt_number: int
    status: str = "COMPLETED"
    result: dict[str, int]
    duration_ms: int = Field(ge=0)
