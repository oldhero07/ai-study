FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml ./
COPY helpdesk ./helpdesk
RUN pip install --no-cache-dir ".[dev]"
COPY frontend ./frontend
COPY data ./data
COPY tests ./tests
EXPOSE 8000 8501
CMD ["uvicorn", "helpdesk.api:app", "--host", "0.0.0.0", "--port", "8000"]
