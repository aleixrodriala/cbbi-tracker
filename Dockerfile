# BTC Tracker Dockerfile
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY main_simple.py .
COPY data_scraper.py .

# Create directory for persistent data
RUN mkdir -p /app/data

# Set environment to use data directory for state
ENV PYTHONUNBUFFERED=1

# Health check
HEALTHCHECK --interval=5m --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import os; exit(0 if os.path.exists('/app/data/tracker_state.json') else 1)"

# Run the simplified tracker (4 metrics: Puell, MVRV, RUPL, RHODL)
CMD ["python", "-u", "main_simple.py"]

