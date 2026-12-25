FROM python:3.12-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libgdk-pixbuf-2.0-0 \
        libffi-dev \
        shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY ai_reviewer/ .

RUN chmod +x entrypoint.sh \
    && pip install --no-cache-dir .

ENV AI_REVIEWER_OUTPUT_DIR=/data/output

VOLUME ["/data/output"]

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]