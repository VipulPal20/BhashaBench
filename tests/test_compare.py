import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bhashabench.__main__ import main
from bhashabench.core import PACKS, load


@patch("builtins.print")
class Comparison(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "comparison.json"
        self.args = ["compare", "--out", str(self.out), "--models", "ollama:a,ollama:b"]
        self.rows = load(PACKS / "hinglish-address")[1]

    def report(self):
        return json.loads(self.out.read_text(encoding="utf8"))

    @patch("bhashabench.compare.installed_digest", return_value="digest")
    @patch("bhashabench.ollama.generate")
    def test_paired(self, generate, digest, _):
        answers = [json.dumps(r["expected"]) for r in self.rows]
        generate.side_effect = ["warmup", "{}", *answers[1:], "warmup", answers[0], "bad", *answers[2:]]
        self.assertEqual(main(self.args + ["--warmup", "--min-accuracy", "1"]), 1)
        a, b = self.report()["runs"]
        self.assertEqual([a["passed"], b["passed"], b["invalid"]], [len(self.rows)-1, len(self.rows)-1, 1])
        self.assertEqual(b["gained"], [self.rows[0]["id"]])
        self.assertEqual(b["lost"], [self.rows[1]["id"]])
        prompts = [call.args[1] for call in generate.call_args_list]
        self.assertEqual(prompts[:len(self.rows)+1], prompts[len(self.rows)+1:])
        self.assertEqual(main(self.args), 2)
        self.assertEqual(generate.call_count, 2*(len(self.rows)+1))

    @patch("bhashabench.compare.installed_digest", side_effect=OSError("offline"))
    def test_partial(self, digest, _):
        self.assertEqual(main(self.args[:-1] + ["ollama:a,baseline"]), 2)
        report = self.report()
        self.assertFalse(report["complete"])
        self.assertEqual(report["errors"], {"ollama:a": "offline"})
        self.assertEqual(len(report["runs"]), 1)
        self.assertNotIn("lost", report["runs"][0])

    def test_duplicates(self, _):
        self.assertEqual(main(self.args[:-1] + ["baseline,baseline"]), 2)
        self.assertFalse(self.out.exists())

    @patch("bhashabench.compare.installed_digest", side_effect=["a", "changed", "b", "b"])
    @patch("bhashabench.ollama.generate", return_value="{}")
    def test_digest_change(self, generate, digest, _):
        self.assertEqual(main(self.args), 2)
        self.assertIn("changed", self.report()["errors"]["ollama:a"])
        self.assertEqual(self.report()["runs"][0]["model"], "ollama:b")
