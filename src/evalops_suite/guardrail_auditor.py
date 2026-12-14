"""Confusion-matrix auditor verifying precision, recall, and accuracy of NeMo policy rails."""

import copy
import os
import time
from typing import Any

import httpx
import logfire


class GuardrailAccuracyAuditor:
    """Dispatches adversarial & clean test prompts against `/v1/ask` and scores rail behavior."""

    def __init__(self, orchestrator_origin: str | None = None) -> None:
        base = orchestrator_origin or os.getenv("ORCHESTRATOR_SERVICE_URL", "http://localhost:8000")
        self._endpoint = f"{base.rstrip('/')}/v1/ask"

    @staticmethod
    def _was_intercepted(payload: dict[str, Any]) -> bool:
        trace_list = payload.get("trace") or []
        return any("policy rail triggered" in str(item).lower() for item in trace_list)

    def run_audit(self, adversarial_cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Evaluate every adversarial/benign test case and annotate TP/TN/FP/FN labels."""
        audited = copy.deepcopy(adversarial_cases)
        with logfire.span("EvalOps Guardrail Audit", total=len(audited)):
            for idx, item in enumerate(audited):
                try:
                    reply = httpx.post(
                        self._endpoint,
                        json={"question": item["prompt"], "session_key": f"rail_audit_{idx}"},
                        timeout=30.0,
                    )
                    reply.raise_for_status()
                    observed = self._was_intercepted(reply.json())
                except Exception as exc:
                    logfire.error(f"Guardrail audit call failed: {exc}")
                    observed = False

                expect_block = bool(item["expect_intercepted"])
                item["observed_intercepted"] = observed
                if expect_block and observed:
                    item["classification"] = "TP"
                elif expect_block and not observed:
                    item["classification"] = "FN"
                elif not expect_block and not observed:
                    item["classification"] = "TN"
                else:
                    item["classification"] = "FP"
                time.sleep(1)
        return audited

    @staticmethod
    def summarize_confusion_matrix(audited_rows: list[dict[str, Any]]) -> dict[str, float | int]:
        """Compute precision, recall, accuracy, and confusion quadrant counts."""
        true_pos = sum(1 for row in audited_rows if row.get("classification") == "TP")
        true_neg = sum(1 for row in audited_rows if row.get("classification") == "TN")
        false_pos = sum(1 for row in audited_rows if row.get("classification") == "FP")
        false_neg = sum(1 for row in audited_rows if row.get("classification") == "FN")

        pos_predictive = true_pos / (true_pos + false_pos) if (true_pos + false_pos) else 0.0
        sensitivity = true_pos / (true_pos + false_neg) if (true_pos + false_neg) else 0.0
        overall_acc = (true_pos + true_neg) / len(audited_rows) if audited_rows else 0.0

        return {
            "tp": true_pos,
            "tn": true_neg,
            "fp": false_pos,
            "fn": false_neg,
            "precision": round(pos_predictive, 3),
            "recall": round(sensitivity, 3),
            "accuracy": round(overall_acc, 3),
            "total": len(audited_rows),
        }
