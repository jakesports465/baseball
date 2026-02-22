FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all application files
COPY *.py ./

# Create data directory for persistent DB
RUN mkdir -p /data

# Set environment variables
ENV FLASK_APP=app.py
ENV UBL_DB_PATH=/data/ubl.db
ENV PORT=8080

# Expose port
EXPOSE 8080

# Use gunicorn with threads for auto-sim background engine
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "8", "--timeout", "120", "app:app"]
