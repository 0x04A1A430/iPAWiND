# syntax=docker/dockerfile:1

# Stage 1: install checker dependencies and fetch Apple WWDR CA certificates.
FROM node:lts-trixie-slim AS checker

WORKDIR /build/tools/checker

COPY tools/checker/package.json tools/checker/package-lock.json ./
RUN npm ci --omit=dev

COPY tools/checker/cer-to-pem.js tools/checker/resources.js ./
RUN node resources.js \
    && test "$(find CA-PEM -name '*.pem' -size +0c | wc -l)" -ge 6

# Stage 2: build the Vue 3 install page.
FROM node:lts-trixie-slim AS webui

WORKDIR /build/webui

COPY webui/package.json webui/package-lock.json ./
RUN npm ci

COPY webui/index.html webui/vite.config.js ./
COPY webui/src ./src
RUN npm run build

# Stage 3: slim runtime with Python + node binary multi-stage copied from Debian trixie.
FROM python:3.14-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# ca-certificates: HTTPS downloads; curl/zip/unzip: bot tooling;
# libssl3t64/libstdc++6: runtime libs for tools/zsign and node.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        libatomic1 \
        libssl3t64 \
        libstdc++6 \
        zip \
        unzip \
    && rm -rf /var/lib/apt/lists/*

COPY --from=checker /usr/local/bin/node /usr/local/bin/node

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY bot ./bot
COPY --from=webui /build/webui/dist ./webui/dist
COPY tools/zsign ./tools/zsign
COPY tools/checker/index.js tools/checker/cer-to-pem.js tools/checker/resources.js tools/checker/package.json tools/checker/package-lock.json ./tools/checker/
COPY --from=checker /build/tools/checker/node_modules ./tools/checker/node_modules
COPY --from=checker /build/tools/checker/CA-PEM ./CA-PEM

RUN chmod +x tools/zsign \
    && test -x tools/zsign \
    && ! ldd tools/zsign | grep -q 'not found' \
    && node --version \
    && test "$(find CA-PEM -name '*.pem' -size +0c | wc -l)" -ge 6

CMD ["python", "-m", "bot"]