"""End-user Streamlit console for governed multi-turn Agentic RAG conversations."""

import os
import time
import uuid

import httpx
import logfire
import streamlit as st

try:
    logfire.configure(token=st.secrets.get("LOGFIRE_WRITE_TOKEN", os.getenv("LOGFIRE_WRITE_TOKEN")))
    TRACE_STATE = "Streaming Traces"
except Exception:
    TRACE_STATE = "Standby (Local)"

st.set_page_config(page_title="Agentic RAG Control Portal", page_icon="🛡️", layout="wide")

if "thread_token" not in st.session_state:
    st.session_state.thread_token = str(uuid.uuid4())
if "transcript" not in st.session_state:
    st.session_state.transcript = []

ORCHESTRATOR_ENDPOINT = os.getenv("ORCHESTRATOR_SERVICE_URL", "http://localhost:8000").rstrip("/")

with st.sidebar:
    st.title("🛡️ Governance & RAG OS")
    st.divider()
    st.success(f"Observability: {TRACE_STATE}")
    st.info(f"Thread ID: {st.session_state.thread_token[:8]}")
    if st.button("Reset Conversation Checkpoint", use_container_width=True, type="primary"):
        st.session_state.transcript = []
        st.session_state.thread_token = str(uuid.uuid4())
        st.rerun()

st.title("Enterprise Infrastructure RAG Copilot")

for entry in st.session_state.transcript:
    with st.chat_message(entry["role"]):
        st.markdown(entry["content"])

if user_prompt := st.chat_input("Ask about Kubernetes orchestration, silicon hardware, or datacenter networking..."):
    st.session_state.transcript.append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)

    with st.chat_message("assistant"):
        reply_payload: dict[str, object] = {}
        with st.status("Running Gate 1 (Rails) → Gate 2 (Cache) → Gate 3 (LangGraph)...", expanded=True) as panel:
            try:
                http_res = httpx.post(
                    f"{ORCHESTRATOR_ENDPOINT}/v1/ask",
                    json={"question": user_prompt, "session_key": st.session_state.thread_token},
                    timeout=60.0,
                )
                http_res.raise_for_status()
                reply_payload = http_res.json()
                for breadcrumb in reply_payload.get("trace", []):
                    st.markdown(f"- `{breadcrumb}`")
                panel.update(label="Execution Complete", state="complete", expanded=False)
            except Exception as exc:
                logfire.error(f"Console request failure: {exc}")
                panel.update(label="Orchestrator Unreachable", state="error")
                st.error("Unable to contact the orchestrator service.")
                st.stop()

        final_answer = str(reply_payload.get("answer", ""))
        stream_target = st.empty()
        rendered_buf = ""
        for ch in final_answer:
            rendered_buf += ch
            stream_target.markdown(f"{rendered_buf}▌")
            time.sleep(0.004)
        stream_target.markdown(final_answer)

        cited_chunks = reply_payload.get("contexts", [])
        if cited_chunks:
            with st.expander(f"Grounded Evidence Chunks ({len(cited_chunks)})"):
                for idx, chunk in enumerate(cited_chunks, start=1):
                    st.caption(f"Passage #{idx}")
                    st.info(chunk)

        st.session_state.transcript.append({"role": "assistant", "content": final_answer})
