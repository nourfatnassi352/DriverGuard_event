# Small official base image (Debian slim) with Python 3.11 (same version as the CI)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OTEL_SERVICE_NAME=driverguard-events-api

WORKDIR /app

# 1) Dependencies first: this layer is cached as long as requirements.txt does not change
COPY requirements.txt .
# setuptools and wheel are not needed to run the API and carry known vulnerabilities (found by Trivy)
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall -y setuptools wheel

# 2) Then the code (changes often -> last layers)
COPY app ./app

# 3) Run as a non-root user (numeric UID so Kubernetes can verify runAsNonRoot)
RUN useradd --system --uid 10001 appuser && chown appuser /app
USER 10001

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
