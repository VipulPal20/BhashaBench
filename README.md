# BhashaBench 0.2

Evaluate structured address extraction on 20 synthetic Hinglish messages. Python 3.10+ with no runtime dependencies. From the extracted project root run

    python -m bhashabench validate
    python -m bhashabench run
    python -m unittest discover -v

With a local Ollama server and an installed model, substitute the exact tag shown by ollama list.

    python -m bhashabench run --model ollama:gemma3 --timeout 120 --min-accuracy 0.8

Optional installation with pip install . provides the bhashabench command and requires setuptools at build time. The source commands work offline.

## Compare models

Install Ollama, start its local service and pull the two tags below. Run from the project root.

    ollama pull qwen2.5:0.5b
    ollama pull qwen2.5:1.5b
    python -m bhashabench compare --models baseline,ollama:qwen2.5:0.5b,ollama:qwen2.5:1.5b --warmup --out reports/trial.json

Or select **Actions → Live model comparison → Run workflow** on GitHub. This manual job downloads both models on a Linux CPU runner, runs the bundled synthetic pack and saves the comparison artifact. Regular CI does not download models.

Models run sequentially in the given order. Each sees the same sample inputs. The first entry is the reference. Gained and lost IDs show which full addresses changed from wrong to right or right to wrong. Invalid counts cover malformed JSON and schema errors. The optional warm-up repeats the first sample once outside the timing window. Prompt caching may affect its latency. Use --hardware to describe your machine.

The default comparison report is reports/comparison.json. Choose a fresh --out for every run. It includes model digests, pack and prompt hashes, per-case predictions, field accuracy, mean and median latency, and environment details. A missing or changed model makes the report incomplete and returns exit code 2. Only completed runs get scores. Exit code 1 means at least one completed model fell below --min-accuracy in a complete comparison.

## Reading a run

The CLI loads and validates the pack, sends each input without gold labels to the selected predictor, grades the raw answer, then writes a report. The default reports/<pack>-<model>.json is replaced on rerun. Use --out reports/trial1.json to preserve a separate run. Reports include raw input, expected values and raw predictions. Use synthetic or approved public data only.

All five string fields must be present exactly once. Extra or missing fields, wrong types and malformed JSON fail all fields. PINs require exact ASCII digits. Text comparison uses NFC, case folding and whitespace normalization. Punctuation and leading zeros matter. Exact accuracy counts samples passing every field. Field scores use the entire dataset as denominator. Mean latency includes any first model load and excludes scoring. Exit status 0 means completed at or above the threshold, 1 means below it, 2 means configuration or execution failure. Transport failures abort the run.

The baseline uses simple patterns and a partial state dictionary. Its rules were revised after inspecting these examples. This small development set tests the harness and cannot estimate population accuracy or certify postal deliverability. For example ha06 corrects a previously stated unit. The baseline misses that correction even though it gets the PIN right.

## Contributing a pack

Copy bhashabench/packs/hinglish-address to a new folder. Update pack.json with a version, instruction, unique field names and optional exact-match regexes in patterns. Use an empty object for patterns if unnecessary. Provide UTF-8 samples.jsonl with one id, input and expected object per line. Keep IDs unique, labels nonempty and document accepted spellings and provenance. Run python -m bhashabench validate --pack ./your-folder and the tests above. Use --pack ./your-folder with an Ollama model for inference. The regex baseline is specific to the bundled pack.

## Release plan

1. v0.1 ships the address pack, offline baseline, local Ollama adapter, JSON reports and CI workflow.
2. v0.2 adds paired Ollama evaluation, run metadata and manual CPU benchmarking. Collect independently reviewed held-out addresses before comparing model quality.
3. Add image inputs, synthetic digit and invoice packs, and tests for ambiguous totals and dates.
4. Add opt-in cloud adapters, paired regression reports and a public contribution guide before publication.
