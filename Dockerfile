FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /etc/pki/tls/certs \
    && ln -sf /etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -c "import duckdb; c=duckdb.connect(); c.execute('INSTALL azure'); c.close()"

COPY ingest_landing.py ingest_bronze.py ingest_silver.py ingest_gold.py main.py ./

# No Azure, os CSVs já devem estar em landing/bike_store.
CMD ["python", "main.py", "--skip-landing"]
