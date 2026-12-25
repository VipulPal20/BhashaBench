"""Local, non-streaming Ollama generation for structured extraction."""

import json
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def generate(model: str, prompt: str, timeout: float, image=None, *, plain=False) -> str:
    """Return raw model text so that the grader sees malformed predictions too."""
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
    }
    if image is not None:
        payload["images"] = [image]
        payload["options"]["num_predict"] = 160
    if plain:
        payload.pop("format")
        payload["options"]["num_predict"] = 24
    request = Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            envelope = json.load(response)
    except HTTPError as exc:
        try:
            with exc:
                detail = exc.read(512).decode("utf-8", errors="replace")
        except (OSError, HTTPException):
            detail = exc.reason
        raise RuntimeError(f"Ollama HTTP {exc.code} for {model}: {detail}") from exc
    except (OSError, HTTPException) as exc:
        raise RuntimeError(f"Local Ollama request failed. Check ollama serve. {exc}") from exc
    except ValueError as exc:
        raise RuntimeError("Invalid JSON from Ollama API") from exc

    if isinstance(envelope, dict) and "error" in envelope:
        raise RuntimeError(f"Ollama error: {envelope['error']}")
    if (
        not isinstance(envelope, dict)
        or envelope.get("done") is not True
        or not isinstance(envelope.get("response"), str)
    ):
        raise RuntimeError("Invalid or incomplete Ollama response envelope")
    return envelope["response"]
