FROM python:3.11-slim

# system deps (weka build deps tu pale inapobidi)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8001 \
    WORKERS=1 \
    RELOAD=0

WORKDIR /app

# ===== Install runtime deps =====
COPY requirements.txt .

# Boreshwa: pip retries/timeout + prefer wheels (kupunguza timeouts)
ENV PIP_DEFAULT_TIMEOUT=180 \
    PIP_RETRIES=10 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_PREFER_BINARY=1

RUN python -m pip install --upgrade pip setuptools wheel && \
    pip install --retries ${PIP_RETRIES} --timeout ${PIP_DEFAULT_TIMEOUT} -r requirements.txt

# ===== Entrypoint =====
# copy entrypoint (kabla ya kubadili user), fix CRLF na ipa +x
COPY entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh

# ===== Source =====
COPY . .

# non-root user
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8001

# Default: tumia entrypoint script (itaheshimu env HOST/PORT/WORKERS/RELOAD)
ENTRYPOINT ["/entrypoint.sh"]
