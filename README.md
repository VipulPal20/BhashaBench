# BhashaBench 0.4

Evaluate structured address extraction on 150 synthetic cases across three packs. Python 3.10+ with no runtime dependencies. From the extracted project root run

    python -m bhashabench validate
    python -m bhashabench run
    python -m unittest discover -v

With a local Ollama server and an installed model, substitute the exact tag shown by ollama list.

    python -m bhashabench run --model ollama:gemma3 --timeout 120 --min-accuracy 0.8

Optional installation with pip install . provides the bhashabench command and requires setuptools at build time. The source commands work offline.

## Vision evaluation

| Pack | Cases | Task |
| --- | ---: | --- |
| hinglish-address v2 | 50 | Extract five fields from Hinglish messages, including corrections |
| indic-digits | 50 | Read 4–8 digits in Latin, Devanagari, Bengali, Gujarati or Tamil script |
| bharat-invoice | 50 | Extract invoice ID, ISO date and final amount from English or Hindi layouts |

    ollama pull moondream:1.8b
    python -m bhashabench run --pack indic-digits --model ollama:moondream:1.8b
    python -m bhashabench run --pack bharat-invoice --model ollama:moondream:1.8b

Alternatively run **Actions → Vision benchmark**. Each pack runs on a separate hosted CPU. Download its artifact for predictions, model digest and CPU details. The images are synthetic font renderings with slight rotation, variable spacing and backgrounds. They do not measure camera or handwriting performance. The original 20 messages are the first 20 rows of the expanded address set. Scores from different pack hashes are not directly comparable.

Image packs declare modality image in pack.json. Each row holds a base64 PNG in image and a reporting group. Only the instruction, input and picture reach the model. Reports omit PNG bytes. The pack hash includes the pictures. Failure counts distinguish malformed responses, blank fields, dropped leading zeros, pattern violations and wrong values. A malformed response counts once. A valid object may contribute several field errors. Group scores count fully correct rows.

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

All required string fields must be present exactly once. Extra or missing fields, wrong types and malformed JSON fail all fields. PINs require exact ASCII digits. Text comparison uses NFC, case folding and whitespace normalization. Punctuation and leading zeros matter. Exact accuracy counts samples passing every field. Field scores use the entire dataset as denominator. Mean latency includes any first model load and excludes scoring. Exit status 0 means completed at or above the threshold, 1 means below it, 2 means configuration or execution failure. Transport failures abort the run.

The baseline uses simple patterns and a partial state dictionary. Its rules were revised after inspecting these examples. This small development set tests the harness and cannot estimate population accuracy or certify postal deliverability. For example ha06 corrects a previously stated unit. The baseline misses that correction even though it gets the PIN right.

## Contributing a pack

Copy bhashabench/packs/hinglish-address to a new folder. Update pack.json with a version, instruction, unique field names and optional exact-match regexes in patterns. Use an empty object for patterns if unnecessary. Provide UTF-8 samples.jsonl with one id, input and expected object per line. Keep IDs unique, labels nonempty and document accepted spellings and provenance. Run python -m bhashabench validate --pack ./your-folder and the tests above. Use --pack ./your-folder with an Ollama model for inference. The regex baseline is specific to the bundled pack.

## Release plan

1. v0.1 ships the address pack, offline baseline, local Ollama adapter, JSON reports and CI workflow.
2. v0.2 adds paired Ollama evaluation, run metadata and manual CPU benchmarking. Collect independently reviewed held-out addresses before comparing model quality.
3. v0.3 adds image inputs, digit and invoice packs, and automated failure analysis.
4. v0.4 adds optional Gemini inference and browser-side rankings.

## Character errors and plain digit OCR

Run **Actions → Plain digit OCR** for a five-image check (one per script) or choose all 50. Import the extracted plain.json into the [hosted explorer](https://vipulpal20.github.io/BhashaBench/). The workflow uses a standard public CPU runner and keeps the artifact for one day.

    python -m bhashabench run --pack indic-digits --model ollama:moondream:1.8b --plain-digits --limit 5

Plain mode asks for ASCII digits without a JSON constraint. Its threshold uses exact bare strings after trimming. The ordinary accuracy and field scores still measure strict JSON extraction. Compare runs on the same IDs and pack hash. A five-case check cannot establish script-level performance.

CER is the sum of field-level Levenshtein distances divided by the total number of reference characters on comparable cases. It uses literal Unicode code points and can exceed 100%. Schema-valid string fields count, including empty strings. In the digit pack, a standalone ASCII digit sequence also counts even when it fails JSON validation. Prose and ambiguous malformed responses are excluded. Always read coverage alongside CER. Zero coverage yields null in JSON and N/A on screen. Invoice CER measures the three extracted values only.

## Gemini and leaderboard

Use a Gemini API key from a verified unbilled project. The client cannot check your billing tier. Cloud calls send prompts and optional PNGs to Google. Use only synthetic or approved public inputs. Avoid sensitive data. Do not paste keys into the public web app or commit them.

For GitHub Actions, create the repository secret GEMINI_API_KEY and select **Gemini benchmark → Run workflow** on main. Confirm the unbilled project and start with one case. The job supports 1, 5 or 50 synthetic examples. Extract gemini.json from the one-day artifact and import it into the hosted explorer. The workflow is manual. It makes no automatic retries.

For local runs, set GEMINI_API_KEY in the process environment and run

    python -m bhashabench run --model gemini:gemini-3.1-flash-lite --pack indic-digits --limit 1
    python -m bhashabench compare --models baseline,gemini:gemini-3.1-flash-lite

Comparison runs use the full pack. Warm-up adds one request per model. Gemini requests use a JSON schema and at least 13 seconds between starts per predictor. Pacing is excluded from latency. Quotas vary. A quota error stops that model. Gemini uses schema-constrained generation while Ollama uses JSON mode, so rankings measure each configured pipeline. Latencies include provider and hardware differences.

The leaderboard recalculates exact scores on the selected report's case IDs. A full run can be rescored on a selected subset. Reports missing an ID, using another pack hash or using a different mode do not qualify. Imported files remain local to your browser tab. Results are user-supplied and unverified.
