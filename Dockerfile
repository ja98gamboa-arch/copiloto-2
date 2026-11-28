# Etapa 1: compila la interfaz web.
FROM node:20-alpine AS interfaz
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.mjs postcss.config.js tailwind.config.js ./
COPY public ./public
COPY src ./src
RUN npm run build

# Etapa 2: backend Python con la interfaz compilada.
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MODO=servidor \
    DATA_DIR=/app/data
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-spa \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend ./backend
COPY --from=interfaz /build/dist ./dist
RUN useradd --create-home --uid 1000 copiloto \
    && mkdir -p /app/data \
    && chown -R copiloto:copiloto /app/data
USER copiloto
WORKDIR /app/backend
EXPOSE 8765
# Solo Caddy llega a este puerto (no se publica en el host). Por eso se confían las cabeceras del proxy.
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765", "--proxy-headers", "--forwarded-allow-ips", "*"]
