"""Sequential paired comparisons on a single immutable sample list."""
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from statistics import median
from urllib.request import urlopen

from . import __version__, baseline, ollama, gemini
from .core import PACKS, prompt


def installed_digest(tag, timeout):
    with urlopen("http://127.0.0.1:11434/api/tags", timeout=timeout) as response:
        models = json.load(response)["models"]
    for model in models:
        if model["name"] in (tag, tag + ":latest") and model.get("digest"):
            return model["digest"]
    raise RuntimeError(f"Missing Ollama model {tag}. Install it with ollama pull {tag}")


def compare(args, folder, spec, rows, digest, evaluate):
    names = [s.strip() for s in args.models.split(",")]
    if len(set(names)) != len(names) or len(names) < 2:
        raise ValueError("provide at least two different comma-separated models")
    bundled = folder.resolve() == (PACKS / "hinglish-address").resolve()
    for name in names:
        if name == gemini.NAME or (name == "baseline" and bundled):
            continue
        if not name.startswith("ollama:") or not name[7:].strip():
            raise ValueError(f"unsupported model {name!r} for this pack")
    out = args.out
    if out.exists():
        raise ValueError(f"choose a new report path, {out} exists")
    prompts = [prompt(spec, r["input"]) for r in rows]
    stamp = datetime.now(timezone.utc).isoformat()
    report = dict(engine=__version__, started_utc=stamp, pack=folder.name,
                  pack_version=spec["version"], sha256=digest, models=names,
                  prompt_sha256=hashlib.sha256(json.dumps(prompts).encode()).hexdigest(),
                  python=platform.python_version(), platform=platform.platform(),
                  hardware=args.hardware, timeout=args.timeout, temperature=0,
                  warmup=args.warmup, runs=[], errors={})
    print("Model | Exact | Invalid | Median ms | Gained / lost vs first")
    for name in names:
        try:
            model_digest = None
            if name == "baseline":
                predict = baseline.extract
            elif name == gemini.NAME:
                predict = gemini.Predictor(spec, args.timeout)
            else:
                tag = name[7:]
                model_digest = installed_digest(tag, args.timeout)

                def predict(text, image=None, model=tag):
                    return ollama.generate(model, prompt(spec, text), args.timeout, image)

            if args.warmup:
                if "image" in rows[0]:
                    predict(rows[0]["input"], rows[0]["image"])
                else:
                    predict(rows[0]["input"])
            run = evaluate(spec, rows, predict)
            if isinstance(predict, gemini.Predictor):
                run.update(provider_version=predict.version, response_schema=True)
            if model_digest and installed_digest(tag, args.timeout) != model_digest:
                raise RuntimeError("model digest changed during run")
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
            report["errors"][name] = str(exc)
            print(f"{name} unavailable: {exc}", file=sys.stderr)
            continue
        run.update(model=name, model_digest=model_digest,
                   median_ms=median(r["ms"] for r in run["results"]),
                   invalid=sum(r["status"] == "invalid_json_or_schema" for r in run["results"]))
        report["runs"].append(run)
        delta = "n/a"
        if report["runs"][0]["model"] == names[0] and name != names[0]:
            pairs = list(zip(report["runs"][0]["results"], run["results"]))
            run["gained"] = [b["id"] for a, b in pairs if a["wrong"] and not b["wrong"]]
            run["lost"] = [b["id"] for a, b in pairs if not a["wrong"] and b["wrong"]]
            delta = f"+{len(run['gained'])} / -{len(run['lost'])}"
        print(f"{name} | {run['passed']}/{len(rows)} | {run['invalid']} | "
              f"{run['median_ms']:.2f} | {delta}", flush=True)
    report["complete"] = not report["errors"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf8") as fp:
        json.dump(report, fp, indent=2, ensure_ascii=False)
    print(f"Report saved to {out}")
    if report["errors"]:
        return 2
    return int(any(r["accuracy"] < args.min_accuracy for r in report["runs"]))
