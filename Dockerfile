FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends gcc curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --timeout=300 --retries=5 -r requirements.txt

COPY . .

RUN mkdir -p /app/output

ENV PYTHONPATH=/app
ENV OUTPUT_DIR=/app/output

RUN python src/app.py --mode dry-run

CMD ["python", "src/app.py", "--mode", "stdio"]
