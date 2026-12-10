# --- Étape 1 : build -------------------------------------------------------
# Installe les dépendances Python dans /install, sans polluer l'image finale.
FROM python:3.13-slim AS build

WORKDIR /build

# Les dépendances sont copiées et installées AVANT le code :
# tant que requirements.txt ne change pas, Docker réutilise cette couche en cache.
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# --- Étape 2 : image finale ------------------------------------------------
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VINCITASKS_DB=/tmp/vincitasks.db

# Correctifs de sécurité Debian publiés après l'image de base (ex. CVE-2026-124851 sur libzstd1),
# puis utilisateur non root dédié (UID 10001). Le cache apt est supprimé pour garder une image légère.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin vincitasks

WORKDIR /app

# On ne récupère que le résultat de l'étape build.
COPY --from=build /install /usr/local
COPY app/ ./app/
COPY wsgi.py .

# Version injectée au build ; déclarée tard pour ne pas invalider le cache des couches précédentes.
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

USER 10001

EXPOSE 8000

# python:3.12-slim ne contient pas curl : on interroge /health avec Python.
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"

CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]
