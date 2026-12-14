"""RAGAS 5-metric quality evaluator plus deterministic Jaccard tool-routing accuracy scorer."""

import asyncio
from collections.abc import Callable
from typing import Any

import logfire
from openai import AsyncOpenAI
import pandas as pd
from ragas.llms import llm_factory
from ragas.metrics.collections import (
    AnswerCorrectness,
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)

from platform_core.settings_loader import PlatformConfig


class RagasEvaluationEngine:
    """Runs chunked RAGAS evaluations using Vertex AI embeddings and rate-limited Groq judging."""

    GROQ_BASE = "https://api.groq.com/openai/v1"
    JUDGE_LLM_ID = "llama-3.1-8b-instant"
    CHUNK_CLIP_CHARS = 600
    MAX_CHUNKS_PER_SAMPLE = 2

    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg

    def _create_judge_dependencies(self) -> tuple[Any, Any]:
        judge_token = self._cfg.groq_judge_token or self._cfg.groq_primary_token or "unconfigured"
        async_client = AsyncOpenAI(api_key=judge_token, base_url=self.GROQ_BASE)
        judge_llm = llm_factory(self.JUDGE_LLM_ID, provider="openai", client=async_client)

        import vertexai
        from ragas.embeddings import GoogleEmbeddings
        from vertexai.language_models import TextEmbeddingModel

        vertexai.init(project=self._cfg.gcp_project, location=self._cfg.gcp_region)
        vertex_model = TextEmbeddingModel.from_pretrained("text-embedding-004")
        ragas_embed = GoogleEmbeddings(
            client=vertex_model,
            model="text-embedding-004",
            use_vertex=True,
            project_id=self._cfg.gcp_project,
            location=self._cfg.gcp_region,
        )
        return judge_llm, ragas_embed

    def _prepare_valid_cases(self, bundle: dict[str, Any]) -> list[dict[str, Any]]:
        ready: list[dict[str, Any]] = []
        for entry in bundle.get("benchmark_cases", []):
            answer_text = str(entry.get("observed_answer", "")).strip()
            if not answer_text:
                continue
            raw_passages = entry.get("observed_contexts") or entry.get("reference_passages") or []
            clipped = [str(p)[: self.CHUNK_CLIP_CHARS] for p in raw_passages[: self.MAX_CHUNKS_PER_SAMPLE]]
            ready.append({**entry, "observed_contexts": clipped})
        return ready

    async def _score_with_backoff(self, metric_obj: Any, inputs: list[dict[str, Any]]) -> list[Any]:
        scored_items: list[Any] = []
        for idx, row in enumerate(inputs):
            if idx > 0:
                await asyncio.sleep(20)
            for retry_step in range(5):
                try:
                    batch_out = await metric_obj.abatch_score([row])
                    scored_items.extend(batch_out)
                    break
                except Exception as exc:
                    if "429" in str(exc) and retry_step < 4:
                        delay = min(45 * (2**retry_step), 240)
                        logfire.warning("Judge rate limit encountered; backing off", seconds=delay)
                        await asyncio.sleep(delay)
                    else:
                        raise
        return scored_items

    @staticmethod
    def _build_metric_frame(col_name: str, cases: list[dict[str, Any]], scores: list[Any]) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {"prompt": case["prompt"][:65], col_name: round(float(score.value), 3)}
                for case, score in zip(cases, scores)
            ]
        )

    @staticmethod
    def score_tool_routing_jaccard(cases: list[dict[str, Any]]) -> pd.DataFrame:
        """Compute exact Jaccard similarity between observed and expected agent tools (0 LLM tokens)."""
        rows: list[dict[str, Any]] = []
        for case in cases:
            actual_set = set(case.get("observed_tools") or [])
            target_set = set(case.get("target_tools") or [])
            union_size = len(actual_set | target_set)
            ratio = len(actual_set & target_set) / union_size if union_size > 0 else 0.0
            rows.append({"prompt": case["prompt"][:65], "tool_routing_score": round(ratio, 3)})
        return pd.DataFrame(rows)

    async def evaluate_suite(
        self,
        bundle: dict[str, Any],
        status_cb: Callable[[str], None] | None = None,
    ) -> dict[str, pd.DataFrame]:
        """Run Faithfulness, AnswerRelevancy, ContextPrecision, ContextRecall, AnswerCorrectness, and Tool Score."""
        cases = self._prepare_valid_cases(bundle)
        if not cases:
            raise ValueError("No populated `observed_answer` samples found; execute Phase 1 first.")

        judge_llm, embedder = self._create_judge_dependencies()
        output_frames: dict[str, pd.DataFrame] = {}

        metric_specs: list[tuple[str, Any, list[dict[str, Any]]]] = [
            (
                "faithfulness",
                Faithfulness(llm=judge_llm),
                [
                    {"user_input": c["prompt"], "response": c["observed_answer"], "retrieved_contexts": c["observed_contexts"]}
                    for c in cases
                ],
            ),
            (
                "answer_relevancy",
                AnswerRelevancy(llm=judge_llm, embeddings=embedder),
                [{"user_input": c["prompt"], "response": c["observed_answer"]} for c in cases],
            ),
            (
                "context_precision",
                ContextPrecision(llm=judge_llm),
                [
                    {"user_input": c["prompt"], "reference": c["ground_truth"], "retrieved_contexts": c["observed_contexts"]}
                    for c in cases
                ],
            ),
            (
                "context_recall",
                ContextRecall(llm=judge_llm),
                [
                    {"user_input": c["prompt"], "reference": c["ground_truth"], "retrieved_contexts": c["observed_contexts"]}
                    for c in cases
                ],
            ),
            (
                "answer_correctness",
                AnswerCorrectness(llm=judge_llm, embeddings=embedder),
                [
                    {"user_input": c["prompt"], "response": c["observed_answer"], "reference": c["ground_truth"]}
                    for c in cases
                ],
            ),
        ]

        for col_key, metric_instance, payload_rows in metric_specs:
            if status_cb:
                status_cb(f"Scoring metric: {col_key}...")
            metric_scores = await self._score_with_backoff(metric_instance, payload_rows)
            output_frames[col_key] = self._build_metric_frame(col_key, cases, metric_scores)

        if status_cb:
            status_cb("Scoring metric: tool_routing_score...")
        output_frames["tool_routing_score"] = self.score_tool_routing_jaccard(cases)
        return output_frames
