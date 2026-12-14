FROM python:3.12-slim

WORKDIR /opt/worker
COPY build/deps/worker-deps.txt ./worker-deps.txt
RUN pip install --no-cache-dir -r worker-deps.txt

COPY src/ ./src/
ENV PYTHONPATH=/opt/worker/src
ENV PYTHONUNBUFFERED=1

EXPOSE 8080
CMD ["uvicorn", "platform_core.ingestion_worker.worker_app:worker_api", "--host", "0.0.0.0", "--port", "8080"]
