# Quick Start Guide

Get the TTS streaming service up and running in 5 minutes.

## Choose Your Setup Method

- **[Docker Setup](#docker-setup)** - Recommended for production and DGX Spark
- **[Local Setup (venv)](#local-setup-without-docker)** - For development and testing

---

## Docker Setup

### Prerequisites Check

```bash
# Check Docker
docker --version
# Should be 24.0 or higher

# Check NVIDIA GPU
nvidia-smi
# Should show your GPU

# Check NVIDIA Docker runtime
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi
# Should show GPU info inside container
```

### Installation

#### 1. Clone and Setup

```bash
# Clone repository
git clone <repository-url>
cd local_stt

# Create environment file
cp .env.example .env

# Create directories
mkdir -p models voices logs
```

#### 2. Build and Start

```bash
# Build Docker image (takes 10-15 minutes first time)
docker-compose build

# Start service
docker-compose up -d

# Watch logs
docker-compose logs -f
```

#### 3. Wait for Model Loading

---

## Local Setup (Without Docker)

### Prerequisites

- **Python 3.10 or 3.11** (⚠️ Python 3.9 NOT supported - causes compilation errors)
- NVIDIA GPU with CUDA (optional, can run on CPU)
- System dependencies: `libsndfile1`, `ffmpeg`

> **Important**: If you're on Python 3.9, you must upgrade to 3.10+ before proceeding.

### Installation

#### 1. Install System Dependencies

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install -y python3.10 python3.10-venv libsndfile1 ffmpeg
python3.10 --version  # Verify: should be 3.10.x or higher
```

**macOS:**
```bash
brew install python@3.11 libsndfile ffmpeg
python3.11 --version  # Verify: should be 3.11.x
```

#### 2. Clone and Setup

```bash
# Clone repository
git clone <repository-url>
cd local_stt

# Create virtual environment (use python3.10 or python3.11)
python3.10 -m venv venv
# or: python3.11 -m venv venv

# Activate virtual environment
source venv/bin/activate  # Linux/macOS
# or: venv\Scripts\activate  # Windows

# Verify Python version
python --version  # Should show 3.10.x or 3.11.x

# Upgrade pip
pip install --upgrade pip
```

#### 3. Install Dependencies

```bash
# Install PyTorch (GPU version)
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121

# Or for CPU only:
# pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu

# Install other dependencies
pip install -r requirements.txt
```

#### 4. Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env (set USE_GPU=true for GPU, false for CPU)
nano .env

# Create directories
mkdir -p models voices logs
```

#### 5. Download Models (Optional)

```bash
# Pre-download XTTS v2 model (~2GB)
python scripts/download_models.py
```

#### 6. Start Service

```bash
# Run with auto-reload (development)
python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# Or run directly
python -m src.main
```

#### 7. Verify Service

```bash
# In a new terminal
curl http://localhost:8000/health
curl http://localhost:8000/status
```

### Quick Tips

- **First run**: Downloads models (~2GB), takes 2-5 minutes
- **GPU vs CPU**: GPU is ~20x faster, set `USE_GPU=true/false` in `.env`
- **Memory**: GPU needs 4-6GB VRAM, CPU needs 8-16GB RAM
- **Logs**: Check `logs/tts_service_*.log` for debugging

---


The service needs to download and load the XTTS v2 model on first start. This takes 2-5 minutes.

Watch the logs until you see:
```
INFO - Model loaded successfully
INFO - TTS model loaded successfully
```

### 4. Verify Service

```bash
# Health check
curl http://localhost:8000/health
# Expected: {"status":"healthy","timestamp":...}

# Service status
curl http://localhost:8000/status
# Should show model loaded and GPU available
```

## First Test

### Option 1: Using the Test Script

```bash
# Install websockets
pip install websockets

# Run test
python examples/test_streaming.py
```

Expected output:
```
============================================================
TTS Streaming Service - Test Suite
============================================================
Testing connection...
✓ Connection successful

Testing text synthesis...
✓ Text synthesis successful (X chunks)

Testing word-by-word mode...
✓ Word mode successful (X chunks)

Testing error handling...
✓ Error handling works (code: INVALID_TYPE)

============================================================
Test Summary
============================================================
✓ PASS: Connection
✓ PASS: Text Synthesis
✓ PASS: Word Mode
✓ PASS: Error Handling

Total: 4/4 tests passed

🎉 All tests passed!
```

### Option 2: Using curl and wscat

```bash
# Install wscat
npm install -g wscat

# Connect to WebSocket
wscat -c ws://localhost:8000/ws/tts

# Send message (paste this):
{"type":"text","content":"Hello world","mode":"sentence","voice_id":"default"}

# You should receive audio chunks and status messages
```

### Option 3: Using Python Client

```bash
# Install dependencies
pip install websockets numpy sounddevice

# Run example client
python examples/client_example.py
```

## Common Issues

### Issue: "Connection refused"

**Solution**: Service not started or still loading
```bash
# Check if running
docker-compose ps

# Check logs
docker-compose logs -f

# Wait for "Model loaded successfully" message
```

### Issue: "GPU not detected"

**Solution**: NVIDIA runtime not configured
```bash
# Check NVIDIA runtime
docker info | grep -i runtime

# If missing, install NVIDIA Container Toolkit:
# https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html

# Restart Docker
sudo systemctl restart docker

# Rebuild and restart
docker-compose down
docker-compose up -d --build
```

### Issue: "Model download fails"

**Solution**: Network or disk space issue
```bash
# Check disk space
df -h

# Check internet connectivity
curl -I https://huggingface.co

# Pre-download models manually
docker-compose run --rm tts-service python scripts/download_models.py
```

## Next Steps

1. **Try Voice Cloning**:
   ```bash
   # Upload a voice sample
   curl -X POST http://localhost:8000/api/voices \
     -F "voice_id=my_voice" \
     -F "audio_file=@your_audio.wav"
   
   # Use it in synthesis
   # (modify client_example.py to use voice_id="my_voice")
   ```

2. **Explore the API**:
   - Open http://localhost:8000/docs for interactive API documentation
   - Read [API_SPECIFICATION.md](API_SPECIFICATION.md) for details

3. **Customize Configuration**:
   - Edit `.env` file
   - Restart: `docker-compose restart`

4. **Monitor Performance**:
   ```bash
   # Watch GPU usage
   watch -n 1 nvidia-smi
   
   # Check metrics
   curl http://localhost:8000/metrics
   ```

## Production Deployment

For production deployment on NVIDIA DGX Spark, see:
- [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) - Complete deployment guide
- [TECHNICAL_PLAN.md](TECHNICAL_PLAN.md) - Architecture details

## Getting Help

1. Check [README.md](README.md) for detailed documentation
2. Review [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) troubleshooting section
3. Check service logs: `docker-compose logs -f`
4. Verify GPU: `nvidia-smi`

## Stopping the Service

```bash
# Stop service
docker-compose down

# Stop and remove volumes
docker-compose down -v

# Stop and remove images
docker-compose down --rmi all
```

## Summary

You now have a working TTS streaming service! 🎉

- **WebSocket API**: `ws://localhost:8000/ws/tts`
- **REST API**: `http://localhost:8000/api/`
- **Documentation**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/health`

Happy streaming! 🎤