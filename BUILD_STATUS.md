# Build status

This repository has been scaffolded from the PyGrid specification.

## Implemented in source
- FastAPI job submission and monitoring endpoints
- PostgreSQL SQLAlchemy models for jobs, tasks, task results and job results
- Redis queue and TTL heartbeat helpers
- Line-based partitioner, deterministic tokenizer, sequential word-count primitives and aggregation
- Worker process with a versioned JSON result payload
- Heartbeat expiry monitor and bounded retry path
- Minimal TypeScript/Vite dashboard
- Docker Compose services for API, three workers, PostgreSQL, Redis and frontend
- Unit tests and setup/failure-demo documentation

## Not yet verified
- `docker compose up --build` has not been run in this environment
- End-to-end multi-worker processing has not been verified
- Container-stop failure recovery has not been verified
- Unit tests have not been executed here

## Known implementation caveats to validate
- Worker assignment/ownership and heartbeat race conditions need integration testing.
- Redis queue entries are not acknowledged transactionally with PostgreSQL.
- Restart recovery for a coordinator crash is not implemented.
- Failure recovery should be exercised with a large enough input to keep tasks active.
