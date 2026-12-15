FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
COPY 04-enterprise-rag/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY 04-enterprise-rag/ /app/
RUN mkdir /data
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["uvicorn","service:app","--host","0.0.0.0","--port","8000"]
