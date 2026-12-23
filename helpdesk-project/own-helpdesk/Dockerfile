FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.13.10
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
COPY helpdesk ./helpdesk
RUN uv sync --locked --extra dev --no-editable
ENV PATH="/app/.venv/bin:$PATH"
COPY frontend ./frontend
COPY data ./data
COPY tests ./tests
COPY scripts ./scripts
EXPOSE 8000 8501
CMD ["uvicorn", "helpdesk.api:app", "--host", "0.0.0.0", "--port", "8000"]
