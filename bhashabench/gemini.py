"""Gemini generateContent for public benchmark inputs only."""
import json
import os
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

MODEL = "gemini-3.1-flash-lite"
NAME = "gemini:" + MODEL
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


class Predictor:
    def __init__(self, spec, timeout):
        self.key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not self.key:
            raise RuntimeError("Set GEMINI_API_KEY for an unbilled Google AI Studio project")
        self.timeout = timeout
        self.spec = spec
        self.next_call = 0
        self.version = None

    def ready(self):
        delay = self.next_call - time.monotonic()
        if delay > 0:
            time.sleep(delay)

    def __call__(self, text, image=None):
        from .core import prompt
        parts = [{"text": prompt(self.spec, text)}]
        if image is not None:
            parts.append({"inlineData": {"mimeType": "image/png", "data": image}})
        fields = self.spec["fields"]
        schema = {"type": "object", "properties": {f: {"type": "string"} for f in fields},
                  "required": fields, "additionalProperties": False}
        body = {"contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"temperature": 0, "responseMimeType": "application/json",
                                     "responseJsonSchema": schema}}
        request = Request(URL, data=json.dumps(body).encode(),
                          headers={"Content-Type": "application/json", "x-goog-api-key": self.key})
        self.next_call = time.monotonic() + 13
        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = json.load(response)
            version = data.get("modelVersion")
            if self.version and self.version != version:
                raise RuntimeError("Gemini model version changed during the run")
            self.version = version
            candidate = data["candidates"][0]
            if candidate.get("finishReason") != "STOP":
                raise RuntimeError("Gemini returned an incomplete answer")
            answer = "".join(part["text"] for part in candidate["content"]["parts"]
                             if not part.get("thought"))
            if not answer.strip():
                raise RuntimeError("Gemini returned an empty answer")
            return answer
        except HTTPError as exc:
            if exc.code == 429:
                raise RuntimeError("Gemini quota exhausted. Stopped without retrying.") from None
            raise RuntimeError(f"Gemini HTTP {exc.code}. Check project access and model availability.") from None
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
            raise RuntimeError("Gemini request failed or response was malformed") from None
