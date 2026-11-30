FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY pygrid ./pygrid
RUN pip install --no-cache-dir .
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "pygrid.main:app", "--host", "0.0.0.0", "--port", "8000"]
