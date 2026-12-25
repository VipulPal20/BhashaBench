import argparse
from collections import Counter
import json
import math
import re
import sys
from pathlib import Path
from statistics import mean
from time import perf_counter

from . import __version__, baseline, ollama, gemini
from .compare import compare
from .metrics import diagnostics
from .core import PACKS, grade, load, prompt


def evaluate(spec, rows, predict):
    results = []
    for row in rows:
        if isinstance(predict, gemini.Predictor):
            predict.ready()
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
    return dict(diagnostics=diagnostics(results, spec["fields"]), failures=dict(reasons.most_common()), groups=groups, total=len(rows), passed=passed, accuracy=passed / len(rows),
                field_accuracy={k: mean(k not in r["wrong"] for r in results) for k in spec["fields"]},
                mean_ms=mean(r["ms"] for r in results), results=results)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bhashabench")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(required=True, dest="command")
    check = commands.add_parser("validate", help="Check pack and labels")
    run = commands.add_parser("run", help="Score predictions and save a JSON report")
    run.add_argument("--plain-digits", action="store_true", help="Request a bare digit string from Ollama")
    run.add_argument("--limit", type=int, help="Score the first N rows for a quick check")
    multi = commands.add_parser("compare", help="Evaluate models on the same ordered samples")
    multi.add_argument("--models", required=True, help="Comma-separated baseline, ollama:TAG or gemini:gemini-3.1-flash-lite")
    multi.add_argument("--hardware", default="unspecified", help="CPU/GPU and memory description")
    multi.add_argument("--warmup", action="store_true", help="Repeat the first input once before timing")
    for sub in (check, run, multi):
        sub.add_argument("--pack", default="hinglish-address", help="Bundled pack name or directory")
    run.add_argument("--model", default="baseline", help=f"baseline, ollama:MODEL or {gemini.NAME}")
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
        if args.limit is not None:
            if not 1 <= args.limit <= len(rows):
                parser.error("limit must be between 1 and the pack size")
            rows = rows[:args.limit]
        if args.plain_digits and (spec["fields"] != ["digits"] or spec.get("modality") != "image"):
            parser.error("--plain-digits requires a digit image pack")
        if args.model == "baseline" and folder.resolve() == (PACKS / "hinglish-address").resolve():
            predict = baseline.extract
        elif args.model == gemini.NAME:
            if args.plain_digits:
                parser.error("Gemini runs require structured mode")
            predict = gemini.Predictor(spec, args.timeout)
        elif args.model.startswith("ollama:") and args.model[7:].strip():
            def predict(text, image=None):
                if args.plain_digits:
                    return ollama.generate(args.model[7:], "Read the number. Return only ASCII digits without spaces. Preserve leading zeros.", args.timeout, image, plain=True)
                return ollama.generate(args.model[7:], prompt(spec, text), args.timeout, image)
        else:
            parser.error("use gemini:gemini-3.1-flash-lite, ollama:MODEL or baseline for the bundled address pack")
        slug = re.sub(r"[^a-zA-Z0-9_-]", "_", args.model)
        if args.plain_digits:
            slug += "-plain"
        if args.limit:
            slug += f"-first{args.limit}"
        out = args.out or Path("reports") / f"{folder.name}-{slug}.json"
        if args.out and out.exists():
            parser.error("--out must be a new file")
        report = evaluate(spec, rows, predict)
        if args.plain_digits:
            for result in report["results"]:
                result["transcription_exact"] = result["raw"].strip() == result["expected"]["digits"]
            report["transcription_passed"] = sum(r["transcription_exact"] for r in report["results"])
        if isinstance(predict, gemini.Predictor):
            report.update(provider_version=predict.version, response_schema=True)
        report.update(mode="plain-digits" if args.plain_digits else "structured", engine=__version__, model=args.model, pack=folder.name,
                      pack_version=spec["version"], sha256=digest)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x" if args.out else "w", encoding="utf-8") as file:
            json.dump(report, file, indent=2, ensure_ascii=False)
        print(f"{args.model} | exact {report['passed']}/{len(rows)} ({report['accuracy']:.1%})"
              f" | mean {report['mean_ms']:.2f} ms")
        for name, value in report["field_accuracy"].items():
            print(f"  {name:<16} {value:.1%}")
        metrics = report["diagnostics"]
        cer = "N/A" if metrics["cer"] is None else f"{metrics['cer']:.2%}"
        print(f"Schema compliant {metrics['schema_valid']}/{len(rows)} | CER {cer} on {metrics['comparable']}/{len(rows)} comparable rows")
        if args.plain_digits:
            print(f"Plain transcription exact {report['transcription_passed']}/{len(rows)}")
        print("Failure counts", report["failures"])
        print("Group results", report["groups"])
        for result in report["results"]:
            if result["wrong"]:
                print(result["id"], result["status"], ", ".join(result["wrong"]))
        print(f"Report saved to {out}")
        return int(report.get("transcription_passed", report["passed"]) / len(rows) < args.min_accuracy)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, re.error) as exc:
        print(f"Benchmark aborted: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
