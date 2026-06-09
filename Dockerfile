# Chat-to-Ads Engine -- production-ish container
FROM python:3.11-slim

# Avoid .pyc files and buffer issues in logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Render.com / generic platforms set $PORT; default to 8000 locally
ENV PORT=8000
EXPOSE 8000

# Use shell form so $PORT expands at runtime
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT}
