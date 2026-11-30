import re
from collections import Counter
from pathlib import Path

TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[''][A-Za-z0-9]+)?")

def count_words(text: str) -> dict[str, int]:
    return dict(Counter(token.lower() for token in TOKEN_RE.findall(text)))

def partition_file(source: Path, target_dir: Path, count: int) -> list[Path]:
    if count < 1:
        raise ValueError("partitions must be at least 1")
    lines = source.read_text(encoding="utf-8").splitlines(keepends=True)
    buckets = [[] for _ in range(count)]
    for index, line in enumerate(lines):
        buckets[min(index * count // max(len(lines), 1), count - 1)].append(line)
    target_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for index, bucket in enumerate(buckets):
        path = target_dir / f"part-{index}.txt"
        path.write_text("".join(bucket), encoding="utf-8")
        paths.append(path)
    return paths

def aggregate(parts: list[dict[str, int]]) -> dict[str, int]:
    result = Counter()
    for part in parts:
        result.update(part)
    return dict(sorted(result.items()))
