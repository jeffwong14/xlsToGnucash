# --- Stage 1: Shared Base ---
FROM alpine:3.23 AS base

RUN apk update && apk upgrade \
    && apk add --no-cache python3 py3-gnucash py3-pip libdbi libdbi-dev libdbi-drivers tzdata \
    && python3 -m venv --system-site-packages /opt/venv

ENV PATH="/opt/venv/bin:$PATH"
ENV TZ="America/New_York"
WORKDIR /app
COPY requirements.txt requirements.txt
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt \
    && python3 -c "import gnucash"

# --- Stage 2: Development (for VS Code Dev Containers) ---
FROM base AS dev

# Install common tools needed for remote coding & VS Code Server on Alpine
RUN apk add --no-cache \
    git \
    curl \
    bash \
    libstdc++ \
    openssh-client

# Override entrypoint so the container stays open for VS Code to attach
CMD ["sleep", "infinity"]

# --- Stage 3: Production (default final stage) ---
FROM base AS prod

COPY xlstognc xlstognc

ENTRYPOINT ["/opt/venv/bin/python", "-m", "xlstognc.Main"]


