# Backend image. Build from the repository root so the `backend` package is
# importable as `backend.main`:
#   docker build -f backend/Dockerfile -t sentineltravel-backend .
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend

RUN mkdir -p /app/data
ENV SENTINELTRAVEL_DB=/app/data/sentineltravel.db

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
