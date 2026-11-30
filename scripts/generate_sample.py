from pathlib import Path
source = Path("data/inputs/sample.txt").read_text(encoding="utf-8")
target = Path("data/inputs/large.txt")
target.write_text(source * 20000, encoding="utf-8")
print(f"Wrote {target} ({target.stat().st_size:,} bytes)")
