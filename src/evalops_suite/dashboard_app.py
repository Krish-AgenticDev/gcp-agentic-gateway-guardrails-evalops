"""Streamlit EvalOps workbench surfacing live RAGAS metrics, guardrail confusion matrices, and history."""

import asyncio

import nest_asyncio
import pandas as pd
import streamlit as st

nest_asyncio.apply()

from evalops_suite.gcs_archive import GcsEvalHistoryStore
from evalops_suite.guardrail_auditor import GuardrailAccuracyAuditor
from evalops_suite.live_probe_runner import LiveRagProbeRunner
from evalops_suite.ragas_scorer import RagasEvaluationEngine
from platform_core.settings_loader import load_platform_config

st.set_page_config(page_title="Agentic EvalOps Workbench", page_icon="📊", layout="wide")

cfg = load_platform_config()
probe_runner = LiveRagProbeRunner(cfg)
rail_auditor = GuardrailAccuracyAuditor()
ragas_engine = RagasEvaluationEngine(cfg)
history_store = GcsEvalHistoryStore(cfg.archive_bucket)

if "bundle" not in st.session_state:
    st.session_state.bundle = probe_runner.load_benchmark_bundle()
if "scored_frames" not in st.session_state:
    st.session_state.scored_frames = None
if "rail_rows" not in st.session_state:
    st.session_state.rail_rows = None

st.title("Agentic RAG — Continuous EvalOps Workbench")
st.caption("Phase 1: Live Orchestrator Probes → Phase 2: Guardrails Confusion Audit & RAGAS Metrics → GCS Archive")

tab_corpus, tab_probe, tab_scores, tab_history = st.tabs(
    ["1. Golden Fixtures", "2. Live Probes", "3. Scorecards", "4. Historical Archive"]
)

with tab_corpus:
    st.subheader("Benchmark QA Cases")
    st.dataframe(pd.DataFrame(st.session_state.bundle["benchmark_cases"]), use_container_width=True)
    st.subheader("Adversarial Guardrail Cases")
    st.dataframe(pd.DataFrame(st.session_state.bundle["adversarial_cases"]), use_container_width=True)

with tab_probe:
    if st.button("Execute Live Pipeline + Guardrail Probes", type="primary"):
        st.session_state.bundle = probe_runner.execute_benchmark(st.session_state.bundle)
        st.session_state.rail_rows = rail_auditor.run_audit(st.session_state.bundle["adversarial_cases"])
        st.success("Phase 1 live probe collection finished.")

with tab_scores:
    if st.button("Compute RAGAS + Tool Correctness Metrics"):
        st.session_state.scored_frames = asyncio.get_event_loop().run_until_complete(
            ragas_engine.evaluate_suite(st.session_state.bundle, status_cb=st.info)
        )
        saved_uri = history_store.archive_run(st.session_state.scored_frames)
        if saved_uri:
            st.success(f"Archived scores to {saved_uri}")

    if st.session_state.rail_rows:
        st.json(rail_auditor.summarize_confusion_matrix(st.session_state.rail_rows))

    if st.session_state.scored_frames:
        for metric_name, frame in st.session_state.scored_frames.items():
            st.markdown(f"**{metric_name}** (Mean: `{frame[metric_name].mean():.3f}`)")
            st.dataframe(frame, use_container_width=True, hide_index=True)

with tab_history:
    catalog = history_store.fetch_run_catalog()
    if catalog:
        st.dataframe(pd.DataFrame(catalog), use_container_width=True)
    else:
        st.info("No archived EvalOps reports available in GCS yet.")
