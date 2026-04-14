# Stock Manager Dockerfile
# Multi-stage build for production deployment

# Build stage
FROM python:3.12-slim AS builder

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    sqlite3 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Production stage
FROM python:3.12-slim AS production

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_ENV=production \
    DEBUG_MODE=False \
    DB_PATH=/app/data/stock.db \
    BACKUP_INTERVAL=3600 \
    RATE_LIMIT_REQUESTS=100 \
    RATE_LIMIT_WINDOW=60

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    sqlite3 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd -r stockuser && useradd -r -g stockuser stockuser

# Set working directory
WORKDIR /app

# Copy Python dependencies from builder stage
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application files
COPY . .

# Create necessary directories
RUN mkdir -p /app/data /app/logs /app/backups /app/static \
    && chown -R stockuser:stockuser /app

# Generate secure secret key
RUN SECRET_KEY=$(openssl rand -hex 32) && \
    echo "SECRET_KEY=$SECRET_KEY" > /app/.env

# Set permissions
RUN chmod +x /app/*.py \
    && chmod 600 /app/.env

# Switch to non-root user
USER stockuser

# Initialize database and create admin user
RUN python -c "from app import init_db, create_user; init_db(); create_user('admin', 'admin123', 'admin', 'Administrator'); print('Database initialized with admin user')"

# Expose port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5000/ || exit 1

# Start the application
CMD ["python", "app.py", "--no-ssl"]
