# Deployment Guide - NVIDIA DGX Spark

## Overview

This guide covers deploying the streaming TTS service on NVIDIA DGX Spark, which features ARM64 architecture with NVIDIA GPUs.

## System Requirements

### Hardware
- **Platform**: NVIDIA DGX Spark (ARM64)
- **GPU**: NVIDIA GPU with CUDA support (A100, H100, or similar)
- **RAM**: Minimum 16GB, recommended 32GB+
- **Storage**: Minimum 20GB free space for models and cache

### Software
- **OS**: Ubuntu 22.04 LTS (ARM64) or compatible
- **Docker**: 24.0+ with NVIDIA Container Runtime
- **NVIDIA Driver**: 535+ (compatible with CUDA 12.x)
- **CUDA**: 12.1+ (provided by container)

## Pre-deployment Checklist

### 1. Verify GPU Access

```bash
# Check NVIDIA driver
nvidia-smi

# Expected output should show GPU details
# +-----------------------------------------------------------------------------+
# | NVIDIA-SMI 535.xx       Driver Version: 535.xx       CUDA Version: 12.x    |
# |-------------------------------+----------------------+----------------------+
# | GPU  Name        Persistence-M| Bus-Id        Disp.A | Volatile Uncorr. ECC |
# | Fan  Temp  Perf  Pwr:Usage/Cap|         Memory-Usage | GPU-Util  Compute M. |
# |===============================+======================+======================|
# |   0  NVIDIA A100-SXM...  On   | 00000000:00:00.0 Off |                    0 |
# | N/A   30C    P0    50W / 400W |      0MiB / 40960MiB |      0%      Default |
# +-------------------------------+----------------------+----------------------+
```

### 2. Verify Docker and NVIDIA Runtime

```bash
# Check Docker version
docker --version
# Should be 24.0 or higher

# Check NVIDIA Container Runtime
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi

# This should show GPU information inside the container
```

### 3. Verify Architecture

```bash
# Confirm ARM64 architecture
uname -m
# Should output: aarch64

# Check Docker platform
docker version --format '{{.Server.Arch}}'
# Should output: arm64
```

## Installation Steps

### Step 1: Clone Repository

```bash
cd /opt  # or your preferred location
git clone <repository-url> tts-service
cd tts-service
```

### Step 2: Configure Environment

Create a `.env` file:

```bash
cat > .env << EOF
# Model Configuration
MODEL_NAME=tts_models/multilingual/multi-dataset/xtts_v2
MODEL_CACHE_DIR=/app/models
VOICE_CACHE_DIR=/app/voices

# GPU Configuration
CUDA_VISIBLE_DEVICES=0
NVIDIA_VISIBLE_DEVICES=all

# Audio Configuration
SAMPLE_RATE=24000
CHUNK_SIZE_MS=40

# Server Configuration
HOST=0.0.0.0
PORT=8000
LOG_LEVEL=INFO

# Resource Limits
MAX_CONNECTIONS=10
MAX_QUEUE_SIZE=100
EOF
```

### Step 3: Create Required Directories

```bash
mkdir -p models voices logs
chmod 755 models voices logs
```

### Step 4: Build Docker Image

```bash
# Build for ARM64 with GPU support
docker build -t tts-service:latest .

# This may take 10-15 minutes on first build
# The image will be approximately 8-10GB
```

### Step 5: Verify Build

```bash
# Check image
docker images | grep tts-service

# Test GPU access in container
docker run --rm --gpus all tts-service:latest python -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}'); print(f'GPU count: {torch.cuda.device_count()}')"

# Expected output:
# CUDA available: True
# GPU count: 1
```

## Deployment Options

### Option 1: Docker Compose (Recommended)

```bash
# Start service
docker-compose up -d

# Check logs
docker-compose logs -f

# Check status
docker-compose ps

# Stop service
docker-compose down
```

### Option 2: Docker Run

```bash
docker run -d \
  --name tts-service \
  --gpus all \
  -p 8000:8000 \
  -v $(pwd)/models:/app/models \
  -v $(pwd)/voices:/app/voices \
  -v $(pwd)/logs:/app/logs \
  --env-file .env \
  --restart unless-stopped \
  tts-service:latest
```

### Option 3: Systemd Service

Create `/etc/systemd/system/tts-service.service`:

```ini
[Unit]
Description=TTS Streaming Service
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/tts-service
ExecStart=/usr/bin/docker-compose up -d
ExecStop=/usr/bin/docker-compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable tts-service
sudo systemctl start tts-service
sudo systemctl status tts-service
```

## Post-Deployment Verification

### 1. Health Check

```bash
# Check service health
curl http://localhost:8000/health

# Expected response:
# {"status":"healthy","timestamp":"2026-02-23T11:20:00Z"}
```

### 2. Status Check

```bash
# Check detailed status
curl http://localhost:8000/status

# Should show model loaded and GPU available
```

### 3. WebSocket Test

```bash
# Install wscat if needed
npm install -g wscat

# Test WebSocket connection
wscat -c ws://localhost:8000/ws/tts

# Send test message:
{"type":"text","content":"Hello world","mode":"sentence","voice_id":"default"}

# You should receive audio chunks in response
```

### 4. Performance Test

```python
# test_performance.py
import asyncio
import websockets
import json
import time

async def test_latency():
    uri = "ws://localhost:8000/ws/tts"
    
    async with websockets.connect(uri) as ws:
        start = time.time()
        
        message = {
            "type": "text",
            "content": "This is a performance test.",
            "mode": "sentence",
            "voice_id": "default"
        }
        await ws.send(json.dumps(message))
        
        first_chunk = None
        while True:
            response = await ws.recv()
            data = json.loads(response)
            
            if data["type"] == "audio" and first_chunk is None:
                first_chunk = time.time()
                print(f"Time to first audio chunk: {(first_chunk - start) * 1000:.2f}ms")
            
            if data["type"] == "status" and data["status"] == "completed":
                end = time.time()
                print(f"Total time: {(end - start) * 1000:.2f}ms")
                break

asyncio.run(test_latency())
```

## Monitoring

### Container Logs

```bash
# Follow logs
docker-compose logs -f tts-service

# Last 100 lines
docker-compose logs --tail=100 tts-service

# Logs with timestamps
docker-compose logs -t tts-service
```

### GPU Monitoring

```bash
# Watch GPU usage
watch -n 1 nvidia-smi

# Or use nvidia-smi dmon for detailed monitoring
nvidia-smi dmon -s pucvmet
```

### Resource Usage

```bash
# Container stats
docker stats tts-service

# Detailed container info
docker inspect tts-service
```

### Application Metrics

Access metrics endpoint:
```bash
curl http://localhost:8000/metrics
```

## Performance Tuning

### GPU Optimization

1. **Mixed Precision**: Already enabled in code (FP16)
2. **Batch Size**: Adjust in config for multiple concurrent requests
3. **Model Caching**: Keep model in GPU memory (default behavior)

### Memory Management

```bash
# Monitor GPU memory
nvidia-smi --query-gpu=memory.used,memory.total --format=csv -l 1

# If memory issues occur, adjust in .env:
MAX_CONNECTIONS=5  # Reduce concurrent connections
```

### Network Optimization

```bash
# Increase network buffer sizes (add to docker-compose.yml)
sysctls:
  - net.core.rmem_max=134217728
  - net.core.wmem_max=134217728
```

## Troubleshooting

### Issue: GPU Not Detected

**Symptoms**: Service starts but uses CPU

**Solutions**:
```bash
# 1. Check NVIDIA runtime
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi

# 2. Verify docker daemon.json
cat /etc/docker/daemon.json
# Should contain:
# {
#   "runtimes": {
#     "nvidia": {
#       "path": "nvidia-container-runtime",
#       "runtimeArgs": []
#     }
#   }
# }

# 3. Restart Docker
sudo systemctl restart docker

# 4. Rebuild container
docker-compose down
docker-compose up -d --build
```

### Issue: Model Download Fails

**Symptoms**: Container starts but model loading fails

**Solutions**:
```bash
# 1. Pre-download models
docker run --rm -v $(pwd)/models:/app/models tts-service:latest python scripts/download_models.py

# 2. Check disk space
df -h

# 3. Check network connectivity
docker run --rm tts-service:latest curl -I https://huggingface.co
```

### Issue: High Latency

**Symptoms**: Slow audio generation

**Solutions**:
```bash
# 1. Check GPU utilization
nvidia-smi

# 2. Verify GPU is being used
docker exec tts-service python -c "import torch; print(torch.cuda.is_available())"

# 3. Check for CPU throttling
cat /proc/cpuinfo | grep MHz

# 4. Reduce concurrent connections
# Edit .env: MAX_CONNECTIONS=3
docker-compose restart
```

### Issue: WebSocket Disconnections

**Symptoms**: Clients disconnect frequently

**Solutions**:
```bash
# 1. Increase timeout in nginx/proxy if used
# proxy_read_timeout 300s;
# proxy_send_timeout 300s;

# 2. Check network stability
ping -c 100 localhost

# 3. Monitor connection count
docker exec tts-service curl http://localhost:8000/status
```

### Issue: Out of Memory

**Symptoms**: Container crashes or GPU OOM errors

**Solutions**:
```bash
# 1. Check GPU memory
nvidia-smi

# 2. Reduce model precision (if needed)
# Edit config: USE_FP16=true

# 3. Limit concurrent requests
# Edit .env: MAX_CONNECTIONS=2

# 4. Clear voice cache
docker exec tts-service rm -rf /app/voices/*
docker-compose restart
```

## Backup and Recovery

### Backup Voice Samples

```bash
# Create backup
tar -czf voices-backup-$(date +%Y%m%d).tar.gz voices/

# Restore backup
tar -xzf voices-backup-20260223.tar.gz
```

### Backup Configuration

```bash
# Backup all configs
tar -czf config-backup-$(date +%Y%m%d).tar.gz .env docker-compose.yml
```

### Disaster Recovery

```bash
# 1. Stop service
docker-compose down

# 2. Restore from backup
tar -xzf voices-backup-20260223.tar.gz
tar -xzf config-backup-20260223.tar.gz

# 3. Rebuild if needed
docker-compose build

# 4. Start service
docker-compose up -d

# 5. Verify
curl http://localhost:8000/health
```

## Security Hardening

### 1. Network Security

```bash
# Use firewall to restrict access
sudo ufw allow from 10.0.0.0/8 to any port 8000
sudo ufw enable
```

### 2. Container Security

Add to `docker-compose.yml`:
```yaml
security_opt:
  - no-new-privileges:true
read_only: true
tmpfs:
  - /tmp
  - /app/tmp
```

### 3. Resource Limits

Add to `docker-compose.yml`:
```yaml
deploy:
  resources:
    limits:
      cpus: '4'
      memory: 16G
    reservations:
      memory: 8G
```

## Scaling Considerations

### Horizontal Scaling

For multiple GPU instances:

```yaml
# docker-compose-multi.yml
services:
  tts-service-gpu0:
    extends:
      file: docker-compose.yml
      service: tts-service
    environment:
      - CUDA_VISIBLE_DEVICES=0
    ports:
      - "8000:8000"
  
  tts-service-gpu1:
    extends:
      file: docker-compose.yml
      service: tts-service
    environment:
      - CUDA_VISIBLE_DEVICES=1
    ports:
      - "8001:8000"
```

### Load Balancing

Use nginx for load balancing:

```nginx
upstream tts_backend {
    least_conn;
    server localhost:8000;
    server localhost:8001;
}

server {
    listen 80;
    
    location /ws/tts {
        proxy_pass http://tts_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

## Maintenance

### Regular Tasks

1. **Daily**: Check logs for errors
2. **Weekly**: Review GPU utilization and performance metrics
3. **Monthly**: Update base images and dependencies
4. **Quarterly**: Review and optimize voice cache

### Update Procedure

```bash
# 1. Backup current state
docker-compose down
tar -czf backup-$(date +%Y%m%d).tar.gz voices/ models/ .env

# 2. Pull updates
git pull

# 3. Rebuild
docker-compose build

# 4. Start with new version
docker-compose up -d

# 5. Verify
curl http://localhost:8000/health
```

## Support and Resources

- **Coqui TTS Documentation**: https://docs.coqui.ai/
- **NVIDIA Container Toolkit**: https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/
- **FastAPI Documentation**: https://fastapi.tiangolo.com/
- **Docker ARM64 Guide**: https://docs.docker.com/build/building/multi-platform/

## Appendix: Complete docker-compose.yml

```yaml
version: '3.8'

services:
  tts-service:
    build:
      context: .
      dockerfile: Dockerfile
    image: tts-service:latest
    container_name: tts-service
    runtime: nvidia
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
      - CUDA_VISIBLE_DEVICES=0
    env_file:
      - .env
    ports:
      - "8000:8000"
    volumes:
      - ./models:/app/models
      - ./voices:/app/voices
      - ./logs:/app/logs
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 60s
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"