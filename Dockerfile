# ==========================================
# RAKSHAKOSH: ENTERPRISE AIR-GAPPED DEPLOYMENT
# Multi-Stage Docker Build
# ==========================================

# NOTE: RakshaKosh uses custom Ollama + Qdrant.
# This Dockerfile runs the FastAPI Python Backend.

FROM python:3.10-slim-bullseye AS builder

WORKDIR /app
COPY requirements.txt .
# Install standard AI dependencies
RUN pip install --no-cache-dir -r requirements.txt
# Additional dependencies for multi-format and defense features
RUN pip install --no-cache-dir python-docx cryptography

FROM python:3.10-slim-bullseye

WORKDIR /app

# Copy dependencies from builder
COPY --from=builder /usr/local/lib/python3.10/site-packages/ /usr/local/lib/python3.10/site-packages/
COPY --from=builder /usr/local/bin/ /usr/local/bin/

# Copy Backend Application
COPY ./backend /app/backend

# Copy configurations
COPY ./config /app/config
COPY ./auth /app/auth
COPY ./rbac /app/rbac

# Environment Variables
ENV PYTHONUNBUFFERED=1
ENV HOST="0.0.0.0"
ENV PORT=8000

# Security (Don't run as root)
RUN useradd -m raksha_operator
RUN mkdir -p /app/backend/uploads_fresh /app/backend/test_docs /app/backend/security /app/logs
RUN chown -R raksha_operator:raksha_operator /app
USER raksha_operator

# Expose API Port
EXPOSE 8000

# Run FastAPI
CMD ["uvicorn", "backend.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
