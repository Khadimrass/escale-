# 1. Le site React (TypeScript, Vite, Tailwind)
FROM node:22-slim AS front
WORKDIR /front
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. L'API Python (agent Gemini, outils, base de connaissances), qui sert aussi le site
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY escale ./escale
COPY eval ./eval
COPY --from=front /front/dist ./frontend/dist

ENV WEB_DIR=/app/frontend/dist PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "uvicorn escale.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
