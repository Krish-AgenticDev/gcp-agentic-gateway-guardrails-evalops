# 03 — Continuous EvalOps Pipeline

All quality verification resides inside [`src/evalops_suite/`](../src/evalops_suite/ragas_scorer.py):

- **Phase 1 (`LiveRagProbeRunner`)**: Invokes `/v1/ask` for golden queries, summarizes long responses concisely to preserve factual claims under TPM limits, and classifies routed tools.
- **Phase 2A (`GuardrailAccuracyAuditor`)**: Measures TP/TN/FP/FN outcomes across out-of-scope, prompt-injection, and legitimate engineering samples.
- **Phase 2B (`RagasEvaluationEngine`)**: Computes `faithfulness`, `answer_relevancy`, `context_precision`, `context_recall`, `answer_correctness`, and Jaccard `tool_routing_score`, persisting snapshots to GCS via `GcsEvalHistoryStore`.
