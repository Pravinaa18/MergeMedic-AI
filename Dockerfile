"""
MergeMedic AI - Docker Configuration

Dockerfile for the backend service.
"""

FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY backend/ ./backend/
copy sample_projects/ ./sample_projects/
copy trap_pack/ ./trap_pack/
copy frontend/ ./frontend/
copy .env.example ./.env.example

# Expose port
EXPOSE 8000

# Create non-root user
RUN useradd -m -u 1000 appuser
USER appuser

# Start the application
CMD ["python", "-m", "uvicorn", "backend.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"]