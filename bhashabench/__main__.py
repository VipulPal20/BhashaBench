import argparse
from collections import Counter
import json
import math
import re
import sys
from pathlib import Path
from statistics import mean
from time import perf_counter

from . import __version__, baseline, ollama
from .compare import compare
from .core import PACKS, grade, load, prompt


def evaluate(spec, rows, predict):
    results = []
    for row in rows:
        start = perf_counter()
        raw = predict(row["input"], row["image"]) if "image" in row else predict(row["input"])
        elapsed = round((perf_counter() - start) * 1000, 3)
        score = grade(raw, spec, row["expected"])
        results.append({**{k: v for k, v in row.items() if k != "image"}, "raw": raw, "ms": elapsed, **score})
    passed = sum(r["status"] == "pass" for r in results)
    reasons = Counter()
    groups = {}
    for result in results:
        group = groups.setdefault(result.get("group", "all"), {"passed": 0, "total": 0})
        group["total"] += 1
        group["passed"] += not result["wrong"]
        if result["status"] == "invalid_json_or_schema":
            reasons["invalid_json_or_schema"] += 1
        elif result["wrong"]:
            predicted = json.loads(result["raw"])
            for key in result["wrong"]:
                value = predicted[key]
                gold = result["expected"][key]
                if not value.strip():
                    reason = "empty"
                elif gold.startswith("0") and value == gold.lstrip("0"):
                    reason = "leading_zero_lost"
                elif key in spec["patterns"] and not re.fullmatch(spec["patterns"][key], value):
                    reason = "format"
                else:
                    reason = "wrong_value"
                reasons[f"{key}.{reason}"] += 1
    return dict(failures=dict(reasons.most_common()), groups=groups, total=len(rows), passed=passed, accuracy=passed / len(rows),
                field_accuracy={k: mean(k not in r["wrong"] for r in results) for k in spec["fields"]},
                mean_ms=mean(r["ms"] for r in results), results=results)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bhashabench")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(required=True, dest="command")
    check = commands.add_parser("validate", help="Check pack and labels")
    run = commands.add_parser("run", help="Score predictions and save a JSON report")
    multi = commands.add_parser("compare", help="Evaluate models on the same ordered samples")
    multi.add_argument("--models", required=True, help="Comma-separated baseline and/or ollama:TAG names")
    multi.add_argument("--hardware", default="unspecified", help="CPU/GPU and memory description")
    multi.add_argument("--warmup", action="store_true", help="Repeat the first input once before timing")
    for sub in (check, run, multi):
        sub.add_argument("--pack", default="hinglish-address", help="Bundled pack name or directory")
    run.add_argument("--model", default="baseline", help="baseline or ollama:MODEL")
    for sub in (run, multi):
        sub.add_argument("--timeout", default=120., type=float)
        sub.add_argument("--min-accuracy", type=float, default=0.)
        sub.add_argument("--out", type=Path, help="New report filename")
    multi.set_defaults(out=Path("reports/comparison.json"))
    args = parser.parse_args(argv)
    try:
        folder = PACKS / args.pack
        if not folder.is_dir():
            folder = Path(args.pack)
        spec, rows, digest = load(folder)
        print(f"{folder.name} v{spec['version']} | {len(rows)} samples | {digest[:12]}")
        if args.command == "validate":
            return 0
        if not 0 <= args.min_accuracy <= 1 or not 0 < args.timeout < math.inf:
            parser.error("accuracy must be 0..1 and timeout must be finite and positive")
        if args.command == "compare":
            return compare(args, folder, spec, rows, digest, evaluate)
        if args.model == "baseline" and folder.resolve() == (PACKS / "hinglish-address").resolve():
            predict = baseline.extract
        elif args.model.startswith("ollama:") and args.model[7:].strip():
            def predict(text, image=None):
                return ollama.generate(args.model[7:], prompt(spec, text), args.timeout, image)
        else:
            parser.error("use ollama:MODEL or baseline for the bundled address pack")
        slug = re.sub(r"[^a-zA-Z0-9_-]", "_", args.model)
        out = args.out or Path("reports") / f"{folder.name}-{slug}.json"
        if args.out and out.exists():
            parser.error("--out must be a new file")
        report = evaluate(spec, rows, predict)
        report.update(engine=__version__, model=args.model, pack=folder.name,
                      pack_version=spec["version"], sha256=digest)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x" if args.out else "w", encoding="utf-8") as file:
            json.dump(report, file, indent=2, ensure_ascii=False)
        print(f"{args.model} | exact {report['passed']}/{len(rows)} ({report['accuracy']:.1%})"
              f" | mean {report['mean_ms']:.2f} ms")
        for name, value in report["field_accuracy"].items():
            print(f"  {name:<16} {value:.1%}")
        print("Failure counts", report["failures"])
        print("Group results", report["groups"])
        for result in report["results"]:
            if result["wrong"]:
                print(result["id"], result["status"], ", ".join(result["wrong"]))
        print(f"Report saved to {out}")
        return int(report["accuracy"] < args.min_accuracy)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, re.error) as exc:
        print(f"Benchmark aborted: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
