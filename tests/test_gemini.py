import io
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from bhashabench import gemini
from bhashabench.core import PACKS, load
from bhashabench.__main__ import evaluate


@patch.dict(os.environ, {"GEMINI_API_KEY": "fake-test-key"})
class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.spec, self.rows, _ = load(PACKS / "indic-digits")

    @patch("bhashabench.gemini.urlopen")
    def test_image(self, send):
        row = self.rows[0]
        output = json.dumps(row["expected"])
        send.return_value = io.BytesIO(json.dumps({
            "modelVersion": "test-model",
            "candidates": [{"finishReason": "STOP", "content": {"parts": [
                {"thought": True, "text": "ignore"}, {"text": output}]}}]
        }).encode())
        predict = gemini.Predictor(self.spec, 20)
        result = evaluate(self.spec, [row], predict)
        self.assertEqual(result["passed"], 1)
        req = send.call_args.args[0]
        self.assertNotIn("fake-test-key", req.full_url)
        self.assertNotIn("fake-test-key", json.dumps(result))
        body = json.loads(req.data)
        parts = body["contents"][0]["parts"]
        self.assertNotIn(row["expected"]["digits"], parts[0]["text"])
        self.assertEqual(parts[1]["inlineData"]["data"], row["image"])
        self.assertEqual(body["generationConfig"]["responseJsonSchema"]["required"], ["digits"])
        self.assertEqual(predict.version, "test-model")

    @patch("bhashabench.gemini.urlopen")
    def test_text_quota(self, send):
        send.side_effect = HTTPError("test", 429, "fake-test-key", {}, None)
        predict = gemini.Predictor(self.spec, 5)
        with self.assertRaisesRegex(RuntimeError, "quota") as exc:
            predict("text")
        self.assertNotIn("fake-test-key", str(exc.exception))
        self.assertEqual(len(json.loads(send.call_args.args[0].data)["contents"][0]["parts"]), 1)
        send.assert_called_once()

    @patch("bhashabench.gemini.urlopen")
    def test_missing_key(self, send):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with self.assertRaisesRegex(RuntimeError, "GEMINI_API_KEY"):
                gemini.Predictor(self.spec, 5)
        send.assert_not_called()

    @patch("bhashabench.gemini.urlopen")
    def test_truncation(self, send):
        send.return_value = io.BytesIO(b'{"candidates":[{"finishReason":"MAX_TOKENS"}]}')
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            gemini.Predictor(self.spec, 5)("test")
