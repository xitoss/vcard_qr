# QR Contact - production image.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY qrcontact ./qrcontact

ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} \
    DATA_DIR=/data \
    TRUST_PROXY=1

# Unprivileged user. /data holds the 1.x cards (contacts/*.vcf, meta/); accounts
# and profiles live in PostgreSQL (DATABASE_URL).
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin qrcontact \
 && mkdir -p /data/contacts /data/meta \
 && chown -R 10001:10001 /data
USER 10001
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)" || exit 1

# One worker so the in-memory rate limiters are shared; threads handle concurrency
# (the PostgreSQL connection pool holds up to 10 connections).
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "8", \
     "--timeout", "30", "--access-logfile", "-", "qrcontact:create_app()"]

LABEL org.opencontainers.image.title="QR Contact" \
      org.opencontainers.image.description="Professional profiles and contact cards behind a printable QR code" \
      org.opencontainers.image.licenses="MIT"
