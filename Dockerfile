# ---- Étape build : installe les dépendances dans /install ----
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS build
WORKDIR /src
# requirements.txt d'abord : cette couche reste en cache tant que les dépendances ne changent pas
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- Étape finale : uniquement le résultat de l'installation + le code ----
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
ENV VINCITASKS_DB=/tmp/vincitasks.db \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# CVE-2026-124851 : l'image de base n'embarque pas encore le correctif de libzstd1.
RUN apt-get update \
    && apt-get install -y --no-install-recommends --only-upgrade libzstd1 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser

COPY --from=build /install /usr/local
# Déclaré tard : une nouvelle version n'invalide que les couches qui suivent, pas apt-get.
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}
WORKDIR /app
COPY app ./app
COPY wsgi.py .

USER 10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]
