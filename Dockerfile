# -------- Builder stage (build wheels + download model) --------
FROM nvidia/cuda:11.8.0-runtime-ubuntu22.04 AS builder

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TOKENIZERS_PARALLELISM=false \
    HF_HOME=/app/cache/huggingface

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-dev \
    build-essential git curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Build python wheels for cached install in runtime stage
COPY requirements.txt /app/requirements.txt
RUN pip3 install --upgrade pip \
    && pip3 wheel --no-cache-dir --wheel-dir /wheels -r /app/requirements.txt

# Ensure huggingface_hub is available for snapshot_download
RUN pip3 install --no-cache-dir huggingface_hub

# Download model at build time (Variant A)
# EmbeddingGemma is gated: requires HF token + accepted license.
RUN --mount=type=secret,id=hf_token \
    mkdir -p /app/models/bge-m3 && \
    python3 -c "from huggingface_hub import snapshot_download; \
token=open('/run/secrets/hf_token').read().strip(); \
snapshot_download( \
    repo_id='BAAI/bge-m3', \
    local_dir='/app/models/bge-m3', \
    token=token \
)"

# -------- Runtime stage (minimal deps) --------
FROM nvidia/cuda:11.8.0-runtime-ubuntu22.04 AS runtime

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    TOKENIZERS_PARALLELISM=false \
    HF_HOME=/app/cache/huggingface

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip \
    ca-certificates \
    poppler-utils \
    tesseract-ocr tesseract-ocr-eng tesseract-ocr-rus \
    libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install wheels (no compilers)
COPY --from=builder /wheels /wheels
RUN pip3 install --upgrade pip \
    && pip3 install --no-cache-dir /wheels/* \
    && rm -rf /wheels

# Copy model from builder
COPY --from=builder /app/models /app/models

# Copy application source
COPY . /app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
