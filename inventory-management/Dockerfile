# Inventory Management System (CISC 327, group 49) as a container.
# Build:  docker build -t cisc327-a4 .
# Run:    docker run --rm -p 5000:5000 cisc327-a4
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install runtime dependencies first so this layer is cached between code changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy only what the app needs to run (no tests, coverage output or git data).
COPY run.py notification_service.py ./
COPY app ./app

# Don't run the web server as root.
RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 5000

# Listen on all interfaces so the app is reachable from outside the container.
CMD ["flask", "--app", "run:app", "run", "--host=0.0.0.0", "--port=5000"]
