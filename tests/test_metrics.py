import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bhashabench.__main__ import main
from bhashabench.metrics import distance, diagnostics
from bhashabench.ollama import generate


class Metrics(unittest.TestCase):
    def test_edits(self):
        for a, b, n in [("01", "1", 1), ("12", "123", 1), ("03", "08", 1),
                        ("", "abc", 3), ("abc", "abc", 0), ("kitten", "sitting", 3)]:
            self.assertEqual(distance(a, b), n)

    def test_coverage(self):
        rows = [dict(status="invalid_json_or_schema", expected={"digits": "0012"}, raw=x)
                for x in ["012", "The number is 0012", ""]]
        self.assertIsNone(diagnostics(rows[1:], ["digits"])["cer"])
        rows.append(dict(status="pass", raw='{"digits":"01"}', expected={"digits":"01"}))
        d = diagnostics(rows, ["digits"])
        self.assertEqual((d["schema_valid"], d["comparable"], d["cer"]), (1, 2, 1/6))

    @patch("bhashabench.ollama.urlopen")
    def test_unconstrained(self, send):
        send.return_value = io.BytesIO(b'{"done":true,"response":"012"}')
        self.assertEqual(generate("demo","read",5,"png",plain=True),"012")
        self.assertNotIn("format", json.loads(send.call_args.args[0].data))

    @patch("builtins.print")
    @patch("bhashabench.ollama.generate", return_value="0463")
    def test_plain(self, generate_mock, _):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"results.json"
            self.assertEqual(main(["run","--pack","indic-digits","--limit","1","--plain-digits",
                                   "--model","ollama:test","--out",str(path),"--min-accuracy","1"]),0)
            r=json.loads(path.read_text(encoding="utf8"))
            self.assertEqual((r["transcription_passed"],r["passed"],r["diagnostics"]["cer"]),(1,0,0))
