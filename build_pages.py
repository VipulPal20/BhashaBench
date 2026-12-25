"""Refresh the static Pages dataset from the three public synthetic packs."""
import json
from pathlib import Path
from bhashabench.core import PACKS, load
from bhashabench.baseline import extract

data = {}
for name in ("hinglish-address", "indic-digits", "bharat-invoice"):
    spec, rows, digest = load(PACKS / name)
    if name == "hinglish-address":
        for row in rows:
            row["baseline"] = extract(row["input"])
    data[name] = dict(spec=spec, rows=rows, digest=digest)
Path("docs/packs.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
