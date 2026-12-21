FROM node:22-bookworm-slim AS private-tests
WORKDIR /private
COPY private/package.json private/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY private/hardhat.config.js private/provider.js ./
COPY private/contracts ./contracts
COPY private/test ./test
RUN npm run compile
CMD ["npm","test"]

FROM node:22-bookworm-slim AS web
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts tailwind.config.cjs postcss.config.cjs ./
COPY public ./public
COPY src ./src
COPY samples/Fees.txt ./samples/Fees.txt
RUN npm run build

FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.lock .
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng tesseract-ocr && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r requirements.lock && useradd --create-home feeroute
COPY alembic.ini .
COPY migrations ./migrations
COPY server ./server
COPY reference/engine.py ./reference/engine.py
COPY samples ./samples
COPY --from=web /app/dist ./dist
USER feeroute
EXPOSE 8047
CMD ["python","-m","uvicorn","server.main:app","--host","0.0.0.0","--port","8047"]

