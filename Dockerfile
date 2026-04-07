FROM python:3.12-slim

WORKDIR /app

# Install system deps for security tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Default: run the test harness
# Override TARGET_URL and INFERENCE_API_KEY via env vars
ENV TARGET_URL=http://host.docker.internal:8111
ENV PYTHONPATH=/app

ENTRYPOINT ["pytest", "harness/", "-v", "--tb=short", "-x"]
