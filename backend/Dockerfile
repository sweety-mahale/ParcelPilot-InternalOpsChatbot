FROM python:3.12-slim

WORKDIR /app

# System deps for psycopg2 / asyncpg build + sentence-transformers
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download the embedding model at build time so runtime is fast
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

COPY . .

EXPOSE 8000

# Startup: run migrations → ingest data (idempotent) → start server
CMD ["sh", "-c", "alembic upgrade head && python -m ingestion.run_ingestion && uvicorn main:app --host 0.0.0.0 --port 8000"]
