from pathlib import Path
from collections import Counter
import re
import sys

text = Path(sys.argv[1]).read_text(encoding="utf-8")
tokens = re.findall(r"[A-Za-z0-9]+(?:[''][A-Za-z0-9]+)?", text)
counts = Counter(token.lower() for token in tokens)
print(dict(sorted(counts.items())))
print(f"total_words={sum(counts.values())} unique_words={len(counts)}")
