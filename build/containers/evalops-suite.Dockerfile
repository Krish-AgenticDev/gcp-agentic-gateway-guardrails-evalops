FROM python:3.12-slim

WORKDIR /opt/evalops
COPY build/deps/evalops-deps.txt ./evalops-deps.txt
RUN pip install --no-cache-dir -r evalops-deps.txt

COPY src/ ./src/
ENV PYTHONPATH=/opt/evalops/src
ENV PYTHONUNBUFFERED=1

EXPOSE 8501
CMD ["streamlit", "run", "src/evalops_suite/dashboard_app.py", "--server.port=8501", "--server.address=0.0.0.0"]
