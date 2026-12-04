FROM python:3.12-slim

WORKDIR /app

# Optional OCR runtime (tesseract-ocr) included cleanly for containerized deployments
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY ai_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY ai_service/ ./
COPY experiments/ ./experiments/

ENV AI_SERVICE_HOST=0.0.0.0
ENV AI_SERVICE_PORT=8001

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
