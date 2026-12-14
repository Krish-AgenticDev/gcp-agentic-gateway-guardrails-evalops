FROM python:3.12-slim

WORKDIR /opt/service
COPY build/deps/api-deps.txt ./api-deps.txt
RUN pip install --no-cache-dir -r api-deps.txt

COPY src/ ./src/
ENV PYTHONPATH=/opt/service/src
ENV PYTHONUNBUFFERED=1

EXPOSE 8080
CMD ["uvicorn", "platform_core.api_server:orchestrator_api", "--host", "0.0.0.0", "--port", "8080"]
