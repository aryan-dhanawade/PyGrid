import pytest
from pydantic import ValidationError
from pygrid.schemas import TaskResultMessage

def test_result_message_validates_attempt():
    msg = TaskResultMessage(task_id="x", worker_id="w1", attempt_number=1, result={"cat": 2}, duration_ms=1)
    assert msg.protocol_version == 1

def test_negative_duration_rejected():
    with pytest.raises(ValidationError):
        TaskResultMessage(task_id="x", worker_id="w1", attempt_number=1, result={}, duration_ms=-1)
