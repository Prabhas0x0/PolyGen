FROM python:3.12-slim
LABEL org.opencontainers.image.title="PolyGen" \
      org.opencontainers.image.description="Local multimodal AI workbench" \
      org.opencontainers.image.authors="Prabhas Chary" \
      org.opencontainers.image.source="https://github.com/Prabhas0x0/PolyGen"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    POLYGEN_HOST=0.0.0.0 POLYGEN_PORT=7860 POLYGEN_DATA=/app/data \
    POLYGEN_OLLAMA_URL=http://ollama:11434 POLYGEN_FETCH_MODELS=1 \
    POLYGEN_FREE_ACCOUNTS="" HF_HUB_OFFLINE=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
# Install CPU wheels first, so pip does not pull multi-GB CUDA dependencies.
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.6,<3" "torchvision>=0.21,<1" \
    && pip install -r requirements.txt
COPY *.py ./
COPY providers/ providers/
COPY static/ static/
COPY artwork/ artwork/
COPY models/ models/
COPY licenses/ licenses/
COPY docker/ docker/
COPY README.md THIRD_PARTY.md ./
RUN mkdir -p /app/data && chmod +x docker/entrypoint.sh
EXPOSE 7860
HEALTHCHECK --interval=15s --timeout=4s --start-period=20m --retries=4 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/health', timeout=3)"
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["python", "app.py"]
