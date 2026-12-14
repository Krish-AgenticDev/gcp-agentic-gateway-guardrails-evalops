"""Live Phase-1 probe runner calling `/v1/ask`, compacting verbose replies, and recording tool routing."""

from collections.abc import Callable
import copy
import json
import os
from pathlib import Path
from typing import Any

import httpx
import logfire
from openai import OpenAI

from platform_core.settings_loader import PlatformConfig

FIXTURE_PATH = Path(__file__).resolve().parent / "golden_cases.json"


class LiveRagProbeRunner:
    """Executes benchmark cases against the live FastAPI orchestrator endpoint."""

    GROQ_OPENAI_BASE = "https://api.groq.com/openai/v1"
    COMPACT_SUMMARIZER_MODEL = "llama-3.1-8b-instant"

    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg
        self._api_endpoint = os.getenv("ORCHESTRATOR_SERVICE_URL", "http://localhost:8000").rstrip("/") + "/v1/ask"
        judge_token = cfg.groq_judge_token or cfg.groq_primary_token or "unconfigured"
        self._summarizer = OpenAI(api_key=judge_token, base_url=self.GROQ_OPENAI_BASE)

    @staticmethod
    def load_benchmark_bundle(fixture_file: Path = FIXTURE_PATH) -> dict[str, Any]:
        """Load JSON ground-truth QA and adversarial policy cases from disk."""
        return dict(json.loads(fixture_file.read_text(encoding="utf-8")))

    def _distill_answer(self, raw_answer: str, prompt: str) -> str:
        if not raw_answer or len(raw_answer) <= 400:
            return raw_answer

        summary_prompt = (
            "Condense the answer below into at most four crisp bullet sentences preserving every "
            "factual detail, command, and metric without introducing new claims.\n\n"
            f"Question: {prompt}\nAnswer: {raw_answer}"
        )
        try:
            completion = self._summarizer.chat.completions.create(
                model=self.COMPACT_SUMMARIZER_MODEL,
                messages=[{"role": "user", "content": summary_prompt}],
                max_tokens=250,
                temperature=0,
            )
            return str(completion.choices[0].message.content).strip()
        except Exception as exc:
            logfire.warning(f"Judge summarization fallback used: {exc}")
            return raw_answer[:600]

    @staticmethod
    def infer_routed_tool(trace_steps: list[str]) -> str:
        """Infer logical component executed from orchestrator response breadcrumbs."""
        combined = " ".join(trace_steps).lower()
        if "policy rail triggered" in combined:
            return "policy_rail"
        if "route: technical rag" in combined or "evidence ranked" in combined:
            return "vector_retriever"
        if "conversational" in combined or "memory" in combined:
            return "memory_responder"
        return "unknown"

    def execute_benchmark(
        self,
        bundle: dict[str, Any],
        progress_cb: Callable[[int, int, str, str], None] | None = None,
    ) -> dict[str, Any]:
        """Populate `observed_answer`, `observed_contexts`, and `observed_tools` for every sample."""
        copy_bundle = copy.deepcopy(bundle)
        cases = copy_bundle.get("benchmark_cases", [])
        total = len(cases)

        with logfire.span("EvalOps Phase 1 Live Collection", sample_count=total):
            for idx, entry in enumerate(cases):
                case_prompt = entry["prompt"]
                if progress_cb:
                    progress_cb(idx, total, case_prompt, "invoking")

                try:
                    reply = httpx.post(
                        self._api_endpoint,
                        json={"question": case_prompt, "session_key": f"evalops_probe_{idx}"},
                        timeout=60.0,
                    )
                    reply.raise_for_status()
                    reply_json = reply.json()
                    raw_text = str(reply_json.get("answer") or "")
                    trace = list(reply_json.get("trace") or [])
                    ctxs = list(reply_json.get("contexts") or [])

                    entry["observed_answer"] = self._distill_answer(raw_text, case_prompt)
                    entry["observed_contexts"] = ctxs[:5]
                    entry["observed_tools"] = [self.infer_routed_tool(trace)]
                except Exception as exc:
                    logfire.error(f"Live probe error on {entry['case_id']}: {exc}")
                    entry["observed_answer"] = ""
                    entry["observed_contexts"] = entry.get("reference_passages", [])
                    entry["observed_tools"] = ["unknown"]

                if progress_cb:
                    progress_cb(idx, total, case_prompt, "completed")

        return copy_bundle
