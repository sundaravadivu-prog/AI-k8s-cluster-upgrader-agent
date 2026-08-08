"""AI-powered upgrade feasibility analyzer using Ollama."""

from __future__ import annotations

import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

PROMPT_PATH = Path(__file__).parent / "prompt.md"


def load_assessment_prompt(source: str, target: str) -> str:
    template = PROMPT_PATH.read_text(encoding="utf-8")
    return (
        template.replace("<SOURCE_VERSION>", source)
        .replace("<TARGET_VERSION>", target)
        .replace("SOURCE_VERSION=<SOURCE_VERSION>", f"SOURCE_VERSION={source}")
        .replace("TARGET_VERSION=<TARGET_VERSION>", f"TARGET_VERSION={target}")
    )


def _release_notes_instruction(source: str, target: str) -> str:
    return f"""
# Additional Context — Release Notes

You MUST review Kubernetes release notes for every minor version between {source} and {target}.
Do not skip intermediate versions.

Use your knowledge of official Kubernetes changelogs and release notes at:
https://kubernetes.io/docs/reference/using-api/deprecation-guide/
https://github.com/kubernetes/kubernetes/tree/master/CHANGELOG

For each version step, identify removals, deprecations, and behavioral changes relevant to this cluster.
"""


def build_user_message(cluster_context: str, source: str, target: str) -> str:
    return f"""{_release_notes_instruction(source, target)}

---

# Live Cluster Data

{cluster_context}

---

Perform the full 17-step assessment defined in your instructions.
Be exhaustive, evidence-based, and conservative. Output the complete report with all required sections.
"""


class UpgradeAnalyzer:
    def __init__(self, model: str | None = None) -> None:
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.1")
        self.ollama_base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        self._verify_ollama()

    def _verify_ollama(self) -> None:
        try:
            resp = requests.get(f"{self.ollama_base}/api/tags", timeout=5)
            resp.raise_for_status()
        except requests.ConnectionError as exc:
            raise ValueError(
                f"Cannot reach Ollama at {self.ollama_base}. "
                "Install from https://ollama.ai and run: ollama serve"
            ) from exc
        except requests.RequestException as exc:
            raise ValueError(f"Ollama check failed: {exc}") from exc

        models = {m.get("name", "").split(":")[0] for m in resp.json().get("models", [])}
        base_model = self.model.split(":")[0]
        if base_model not in models and self.model not in models:
            raise ValueError(
                f"Model '{self.model}' not found in Ollama. "
                f"Pull it with: ollama pull {self.model}"
            )

    def analyze(
        self,
        cluster_context: str,
        source: str,
        target: str,
        *,
        stream: bool = True,
    ):
        system_prompt = load_assessment_prompt(source, target)
        user_message = build_user_message(cluster_context, source, target)
        return self._analyze_ollama(system_prompt, user_message, stream=stream)

    def _analyze_ollama(self, system_prompt: str, user_message: str, *, stream: bool):
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "stream": stream,
            "options": {"temperature": 0.2},
        }

        if stream:
            return self._ollama_stream(payload)

        resp = requests.post(
            f"{self.ollama_base}/api/chat",
            json=payload,
            timeout=600,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]

    def _ollama_stream(self, payload: dict):
        with requests.post(
            f"{self.ollama_base}/api/chat",
            json=payload,
            stream=True,
            timeout=600,
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line:
                    continue
                chunk = json.loads(line)
                content = chunk.get("message", {}).get("content", "")
                if content:
                    yield content
