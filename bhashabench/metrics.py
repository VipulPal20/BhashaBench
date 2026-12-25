"""Character error rate over comparable, explicitly identified fields."""
import json


def distance(reference, prediction):
    prev = list(range(len(reference) + 1))
    for i, actual in enumerate(prediction, 1):
        curr = [i]
        for j, expected in enumerate(reference, 1):
            curr.append(min(prev[j] + 1, curr[-1] + 1,
                            prev[j - 1] + (expected != actual)))
        prev = curr
    return prev[-1]


def diagnostics(results, fields):
    valid = 0
    counts = {k: {"edits": 0, "characters": 0, "cases": 0} for k in fields}
    for row in results:
        raw = row["raw"].strip()
        if row["status"] != "invalid_json_or_schema":
            valid += 1
            values = json.loads(raw)
        elif fields == ["digits"] and raw.isascii() and raw.isdecimal():
            values = {"digits": raw}
        else:
            continue
        row["character_edits"] = {}
        for key in fields:
            expected = row["expected"][key]
            edits = distance(expected, values[key])
            row["character_edits"][key] = edits
            counts[key]["edits"] += edits
            counts[key]["characters"] += len(expected)
            counts[key]["cases"] += 1
    total = sum(item["characters"] for item in counts.values())
    return dict(schema_valid=valid, schema_rate=valid / len(results),
                cer=sum(item["edits"] for item in counts.values()) / total if total else None,
                comparable=counts[fields[0]]["cases"], by_field=counts)
