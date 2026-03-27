FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY finetuned_sbert_minilm/ ./finetuned_sbert_minilm/
COPY src/ ./src/

EXPOSE 8000

CMD uvicorn src.app.main:app --host 0.0.0.0 --port ${PORT:-8000}
