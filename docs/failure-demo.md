# Worker failure demonstration

1. Generate a larger input: `python scripts/generate_sample.py`.
2. Submit `large.txt` with 64 or more partitions from the dashboard.
3. While the tasks are running, stop one worker: `docker compose stop worker-2`.
4. Wait for the heartbeat TTL to expire (up to roughly 10 seconds).
5. Inspect the task table and API logs. The abandoned task should return to the queue and be attempted by a healthy worker.
6. Confirm the final result is present and the job reaches `COMPLETED`.

For a deterministic failure demo, stop a worker while its dashboard panel shows a current task. Small jobs may finish before there is time to stop a container.
