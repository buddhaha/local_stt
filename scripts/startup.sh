#!/bin/bash
# Startup script for TTS service container

set -e

echo "==================================="
echo "TTS Streaming Service - Startup"
echo "==================================="

# Check GPU availability
if command -v nvidia-smi &> /dev/null; then
    echo "Checking GPU..."
    nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
else
    echo "WARNING: nvidia-smi not found. GPU may not be available."
fi

# Create directories
echo "Creating directories..."
mkdir -p /app/models /app/voices /app/logs

# Check if models need to be downloaded
if [ ! -d "/app/models" ] || [ -z "$(ls -A /app/models)" ]; then
    echo "Models directory is empty. Downloading models..."
    python scripts/download_models.py
else
    echo "Models directory exists and is not empty."
fi

# Start the service
echo "Starting TTS service..."
exec python -m uvicorn src.main:app --host 0.0.0.0 --port 8000

