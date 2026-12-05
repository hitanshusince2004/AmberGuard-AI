FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AMBERGUARD_ENV=production \
    AMBERGUARD_API_HOST=0.0.0.0 \
    AMBERGUARD_API_PORT=8000 \
    AMBERGUARD_PUBLIC_DEMO_MODE=true \
    AMBERGUARD_PUBLIC_DEMO_PROJECT_ID=dc-ph2-swg-2026 \
    AMBERGUARD_SQLITE_PATH=/tmp/amberguard/amberguard.db \
    AMBERGUARD_UPLOAD_DIR=/tmp/amberguard/uploads \
    AMBERGUARD_DATA_DIR=/app/data

WORKDIR /app/backend

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY backend/scripts ./scripts
COPY data/synthetic/dc_switchgear_pkg /app/data/synthetic/dc_switchgear_pkg

RUN mkdir -p /tmp/amberguard/uploads

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/health', timeout=3)"

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
