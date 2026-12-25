"""Data-only pack loader and deterministic extraction scoring."""
import base64
import hashlib
import json
import re
import unicodedata
from pathlib import Path

PACKS = Path(__file__).parent / "packs"


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def normalize(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def grade(raw, spec, expected):
    fields = spec["fields"]
    try:
        obj = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        obj = None
    if not isinstance(obj, dict) or obj.keys() != expected.keys() or not all(
        isinstance(v, str) for v in obj.values()
    ):
        return {"status": "invalid_json_or_schema", "wrong": fields}

    wrong = []
    for key in fields:
        pattern = spec["patterns"].get(key)
        if pattern is not None:
            correct = re.fullmatch(pattern, obj[key]) and obj[key] == expected[key]
        else:
            correct = normalize(obj[key]) == normalize(expected[key])
        if not correct:
            wrong.append(key)
    return {"status": "mismatch" if wrong else "pass", "wrong": wrong}


def load(folder):
    config = (folder / "pack.json").read_text(encoding="utf-8-sig")
    data = (folder / "samples.jsonl").read_text(encoding="utf-8-sig")
    spec = json.loads(config, object_pairs_hook=unique)
    fields = spec["fields"]
    if not (isinstance(fields, list) and fields and all(
        isinstance(f, str) and f.strip() for f in fields
    ) and len(set(fields)) == len(fields) and isinstance(spec["patterns"], dict)
            and spec["patterns"].keys() <= set(fields) and spec["instruction"].strip()
            and spec["version"].strip()):
        raise ValueError("invalid pack definition")
    seen = set()
    rows = []
    for number, line in enumerate(data.splitlines(), 1):
        row = json.loads(line, object_pairs_hook=unique)
        gold = row["expected"]
        if spec.get("modality", "text") not in ("text", "image"):
            raise ValueError("unsupported modality")
        if spec.get("modality") == "image":
            data_bytes = base64.b64decode(row["image"], validate=True)
            if not (data_bytes.startswith(bytes.fromhex("89504e470d0a1a0a0000000d49484452"))
                    and data_bytes.endswith(bytes.fromhex("49454e44ae426082"))):
                raise ValueError(f"expected a PNG at line {number}")
        elif "image" in row:
            raise ValueError("image requires an image pack")
        if not isinstance(row.get("group", ""), str):
            raise ValueError("group must be a string")
        if not (isinstance(row["id"], str) and row["id"].strip() and row["id"] not in seen
                and isinstance(row["input"], str) and row["input"].strip()
                and isinstance(gold, dict) and gold.keys() == set(fields)
                and all(isinstance(v, str) and v.strip() for v in gold.values())
                and grade(json.dumps(gold), spec, gold)["status"] == "pass"):
            raise ValueError(f"invalid sample or duplicate id at line {number}")
        seen.add(row["id"])
        rows.append(row)
    if not rows:
        raise ValueError("empty sample file")
    digest = hashlib.sha256((config + "\n" + data).encode()).hexdigest()
    return spec, rows, digest


def prompt(spec, text):
    return (spec["instruction"] + "\nReturn just one JSON object with exactly these keys: "
            + ", ".join(spec["fields"]) + "\nInput: " + json.dumps(text, ensure_ascii=False))
