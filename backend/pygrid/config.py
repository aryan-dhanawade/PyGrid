import os
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://pygrid:pygrid_dev@localhost:5432/pygrid")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
DATA_DIR = Path(os.getenv("DATA_DIR", "/shared"))
HEARTBEAT_TTL = int(os.getenv("HEARTBEAT_TTL", "10"))
MAX_ATTEMPTS = int(os.getenv("MAX_ATTEMPTS", "3"))
