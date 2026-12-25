import io
import json
import unittest
from unittest.mock import patch

from bhashabench import ollama
from bhashabench.core import PACKS, load, prompt
from bhashabench.__main__ import evaluate


class Vision(unittest.TestCase):
    def test_pack_integrity(self):
        for name in ["indic-digits", "bharat-invoice"]:
            spec, rows, _ = load(PACKS / name)
            self.assertEqual(len(rows), 50)
            self.assertEqual(len({r["image"] for r in rows}), 50)
            answers = iter(json.dumps(r["expected"]) for r in rows)
            report = evaluate(spec, rows, lambda text, image: next(answers))
            self.assertEqual(report["passed"], 50)
            self.assertFalse(report["failures"])
            self.assertNotIn("image", report["results"][0])
            self.assertEqual(sum(g["total"] for g in report["groups"].values()), 50)

    @patch("bhashabench.ollama.urlopen")
    def test_image_request(self, send):
        spec, rows, _ = load(PACKS / "bharat-invoice")
        row = rows[0]
        send.return_value = io.BytesIO(b'{"response":"{}","done":true}')
        ollama.generate("vision", prompt(spec, row["input"]), 5, row["image"])
        payload = json.loads(send.call_args.args[0].data)
        self.assertEqual(payload["images"], [row["image"]])
        for value in row["expected"].values():
            self.assertNotIn(value, payload["prompt"])

    def test_failure_types(self):
        spec, rows, _ = load(PACKS / "indic-digits")
        predictions = iter([json.dumps({"digits": rows[0]["expected"]["digits"].lstrip("0")}),
                            '{"digits":"a"}', '{"digits":""}', 'oops'])
        report = evaluate(spec, rows[:4], lambda text, image: next(predictions))
        self.assertEqual(report["failures"], {"digits.leading_zero_lost": 1,
                         "digits.format": 1, "digits.empty": 1, "invalid_json_or_schema": 1})
