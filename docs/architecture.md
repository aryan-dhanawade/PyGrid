# Architecture

```text
Browser -> Vite dashboard -> FastAPI coordinator
                              |             |
                         PostgreSQL       Redis
                         durable state   queue + TTL heartbeats
                              ^
                              |
                   worker containers (HTTP result protocol)
                              |
                    shared input/partition volume
```

The API owns job creation, partition metadata, task state transitions, retries and aggregation. Workers only execute the built-in word-count operation. Redis is used for dispatch and expiring heartbeat records; PostgreSQL is authoritative.

## Task lifecycle

`PENDING -> RUNNING -> COMPLETED`; a failed or abandoned attempt returns to `PENDING` while attempts remain, otherwise it becomes `FAILED`.

Workers pop task IDs from Redis, request the assignment from the API, read the shared partition file, and post a versioned JSON result. The API checks the current attempt before committing it. This is at-least-once execution, not exactly-once execution.
