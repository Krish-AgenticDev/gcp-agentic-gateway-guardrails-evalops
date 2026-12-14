FROM python:3.12-slim

WORKDIR /opt/console
COPY build/deps/console-deps.txt ./console-deps.txt
RUN pip install --no-cache-dir -r console-deps.txt

COPY src/ ./src/
ENV PYTHONPATH=/opt/console/src
ENV PYTHONUNBUFFERED=1

EXPOSE 8501
CMD ["streamlit", "run", "src/chat_console/chat_portal.py", "--server.port=8501", "--server.address=0.0.0.0"]
