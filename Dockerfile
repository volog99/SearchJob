# Immagine unica: build del frontend + backend FastAPI che serve anche l'interfaccia
FROM oven/bun:1 AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/bun.lock* ./
RUN bun install
COPY ./frontend ./
RUN rm -f .env && bun run build   # API sulla stessa origine

FROM python:3.14
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
# OCR italiano (facoltativo per il software, incluso nell'immagine) e dipendenze di Chromium
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ita \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /uvx /bin/
WORKDIR /app/backend
ENV PATH="/app/backend/.venv/bin:$PATH"
COPY backend/pyproject.toml backend/uv.lock* ./
RUN uv sync --no-install-project
COPY ./backend ./
# Registro degli errori di sviluppo, letto dalla pagina Errori (scheda «Sviluppo»)
COPY docs/ottimizzazione/errori.md /app/docs/ottimizzazione/errori.md
COPY --from=frontend-build /app/backend/searchjob/frontend ./searchjob/frontend
RUN uv sync && (uv run playwright install --with-deps chromium || true)
CMD ["bash", "-c", "bash scripts/prestart.sh && fastapi run --workers 1 searchjob/main.py"]
