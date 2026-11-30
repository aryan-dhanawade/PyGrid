# PyGrid

PyGrid is a miniature distributed MapReduce engine that runs a word-count job across independent worker containers. A FastAPI coordinator partitions an input text file, stores job and task state in PostgreSQL, dispatches task IDs through Redis, and aggregates worker results. A small TypeScript dashboard makes execution observable. It is intentionally a constrained systems demonstration, not a Spark replacement.

## Quick start

**You do not need to install Redis or PostgreSQL on your machine.** Docker Compose starts both as containers.

Requirements:
- Docker Desktop (Windows/macOS) or Docker Engine + Compose plugin (Linux)
- Git (for GitHub workflow)
- Python 3.12+ only if you want to run the sample generator or tests locally

```bash
git clone <your-repository-url>
cd pygrid
cp .env.example .env
docker compose up --build
```

On Windows PowerShell, use `Copy-Item .env.example .env` instead of `cp`.

Open:
- Dashboard: http://localhost:5173
- API documentation: http://localhost:8000/docs
- Health check: http://localhost:8000/api/health

The first build downloads container images and Python/Node dependencies. Keep the terminal open to see logs.

## Run a job

Choose `sample.txt`, set a partition count (for example, 8), and click **Run word count**. The dashboard polls job, task and worker endpoints while work is active. The final panel shows total words, unique words and the 30 most frequent tokens.

API example:

```bash
curl -X POST http://localhost:8000/api/jobs \
  -H "Content-Type: application/json" \
  -d '{"input_file":"sample.txt","partitions":8}'
```

The API responds immediately with a job ID. Query it:

```bash
curl http://localhost:8000/api/jobs/<JOB_ID>
curl http://localhost:8000/api/jobs/<JOB_ID>/tasks
curl http://localhost:8000/api/jobs/<JOB_ID>/result
```

## Services

| Service | Responsibility |
|---|---|
| `api` | FastAPI coordinator, partitioning, scheduling, retries, aggregation |
| `worker-1..3` | Independent word-count worker processes |
| `postgres` | Durable jobs, tasks, attempts and final results |
| `redis` | Pending-task queue and expiring worker heartbeat keys |
| `frontend` | Vite + TypeScript dashboard |

## API endpoints

- `POST /api/jobs` submit a word-count job
- `GET /api/jobs` list recent jobs
- `GET /api/jobs/{job_id}` job summary and progress
- `GET /api/jobs/{job_id}/tasks` task states
- `GET /api/jobs/{job_id}/result` final result
- `GET /api/workers` active workers
- `GET /api/health` coordinator health
- `GET /docs` interactive OpenAPI docs

## Failure injection

Generate a larger input to give yourself time to stop a worker:

```bash
python scripts/generate_sample.py
```

Submit `large.txt` with 64-128 partitions, then run:

```bash
docker compose stop worker-2
```

Wait for the heartbeat TTL to expire. The coordinator should detect the worker as missing and requeue its unfinished task. Check the dashboard and API logs, then verify the job result. See [docs/failure-demo.md](docs/failure-demo.md).

Workers use `restart: "no"` so Docker does not silently restart the failed worker and spoil the demonstration.

## Tests

Run the backend unit tests locally:

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check .
```

The unit tests cover tokenization, line-boundary partitioning, aggregation and protocol validation. They do not replace a full Docker integration test.

## Benchmark methodology

Compare sequential local word count with distributed execution using the same generated input and partition count. Record input bytes, partitions, worker count, elapsed wall-clock time, throughput (input bytes / seconds), retry count and whether the output matches the sequential oracle. Do not assume distributed execution is faster: container startup, scheduling, HTTP, Redis, serialization and database writes can dominate small workloads. Record actual measurements after running the system.

## Engineering trade-offs

- PostgreSQL is the durable source of truth for job/task/result state; Redis can be rebuilt and is not used to decide whether a task completed.
- Redis is used for ephemeral worker liveness and dispatch, which suit TTL keys and a simple queue.
- Workers run one fixed operation instead of arbitrary client-supplied Python, avoiding unsafe remote code execution.
- Execution is at least once. A worker can compute and lose its response; the coordinator validates attempt numbers and commits the first valid result. This is not an exactly-once guarantee.
- Shared-volume partition files keep the demo small. A real deployment would use object storage or distributed storage.
- Distributed execution can be slower than sequential execution on small inputs because coordination overhead can exceed useful computation.

## Known limitations

- Single coordinator; no leader election or high availability.
- Shared Docker volume is used for input and partition files.
- No authentication or multi-tenancy. Bind only to trusted local development environments.
- Redis queue delivery is simple list-based dispatch, not a durable workflow engine.
- Worker recovery and duplicate handling are intentionally bounded and should be stress-tested before production use.
- The heartbeat recovery loop is a demo implementation, not a production-grade lease/ownership protocol.

## GitHub

Before publishing:
1. Keep `.env` out of Git. `.gitignore` already excludes it.
2. Change the development database password in your local `.env` if you expose services beyond localhost.
3. Do not commit secrets or production data.
4. Add a screenshot or short GIF of the dashboard after you have run it.
5. Push the project:

```bash
git init
git add .
git commit -m "Build PyGrid distributed MapReduce demo"
git branch -M main
git remote add origin https://github.com/<your-username>/pygrid.git
git push -u origin main
```
