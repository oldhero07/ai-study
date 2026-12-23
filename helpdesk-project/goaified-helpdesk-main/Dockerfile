FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --default-timeout=120 uv && \
    UV_HTTP_TIMEOUT=120 uv pip install --system --no-cache -r requirements.txt

COPY . .

EXPOSE 8000
