import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from bhashabench.ollama import generate


@patch("bhashabench.ollama.urlopen")
class OllamaTests(unittest.TestCase):
    def test_local_json_generation(self, send):
        send.return_value = io.BytesIO(b'{"done":true,"response":"bad prediction"}')
        self.assertEqual(generate("demo:1b", "पता", 2.5), "bad prediction")
        request = send.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/generate")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(send.call_args.kwargs["timeout"], 2.5)
        self.assertEqual(json.loads(request.data), {
            "model": "demo:1b", "prompt": "पता", "format": "json",
            "stream": False, "options": {"temperature": 0},
        })

    def test_invalid_envelopes(self, send):
        for body in [b"invalid", b"[]", b'{"done":true}', b'{"error":"busy"}',
                     b'{"done":false,"response":"partial"}', b'{"done":true,"response":1}']:
            with self.subTest(body=body), self.assertRaises(RuntimeError):
                send.return_value = io.BytesIO(body)
                generate("demo", "test", 1)

    def test_transport_errors(self, send):
        for error in [TimeoutError(), URLError("refused")]:
            with self.subTest(error=error), self.assertRaises(RuntimeError):
                send.side_effect = error
                generate("demo", "test", 1)

    def test_missing_model(self, send):
        send.side_effect = HTTPError("local", 404, "Missing", {}, io.BytesIO(b"no model"))
        with self.assertRaisesRegex(RuntimeError, "404.*no model"):
            generate("demo", "test", 1)
