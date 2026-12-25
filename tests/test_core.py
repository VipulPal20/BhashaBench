import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bhashabench.core import PACKS, load, grade
from bhashabench.__main__ import main, evaluate


class Benchmark(unittest.TestCase):
    def setUp(self):
        self.folder = PACKS / "hinglish-address"
        self.spec, self.rows, _ = load(self.folder)
        self.gold = self.rows[0]["expected"]

    def score(self, **updates):
        return grade(json.dumps(self.gold | updates), self.spec, self.gold)

    def test_gold(self):
        self.assertIn(len(self.rows), (20, 50))
        answers = iter(json.dumps(r["expected"]) for r in self.rows)
        self.assertEqual(evaluate(self.spec, self.rows, lambda _: next(answers))["accuracy"], 1)

    def test_normalization(self):
        self.assertEqual(self.score(city="  GHAZIABAD  ")["status"], "pass")
        for pin in ["201002", "201001 ", "२०१००१"]:
            self.assertEqual(self.score(pincode=pin)["wrong"], ["pincode"])

    def test_schema(self):
        for raw in ["oops", "[]", "{}", '{"flat":"1",' + json.dumps(self.gold)[1:]]:
            self.assertEqual(len(grade(raw, self.spec, self.gold)["wrong"]), 5)
        self.assertEqual(self.score(flat=302)["status"], "invalid_json_or_schema")
        self.assertEqual(self.score(extra="")["status"], "invalid_json_or_schema")

    def test_duplicates(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "pack.json").write_text(json.dumps(self.spec))
            (path / "samples.jsonl").write_text((json.dumps(self.rows[0]) + "\n") * 2)
            with self.assertRaises(ValueError):
                load(path)

    @patch("builtins.print")
    @patch("bhashabench.ollama.generate")
    def test_cli(self, generate, _):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "run.json"
            generate.return_value = "oops"
            args = ["run", "--model", "ollama:test", "--out", str(out), "--min-accuracy", ".5"]
            self.assertEqual(main(args), 1)
            self.assertEqual(json.loads(out.read_text(encoding="utf8"))["passed"], 0)
            self.assertEqual(generate.call_count, len(self.rows))
            self.assertNotIn("Uttar Pradesh", generate.call_args_list[0].args[1])
            generate.side_effect = RuntimeError("offline")
            self.assertEqual(main(args[:3]), 2)
