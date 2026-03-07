# Troubleshooting Guide

Common issues and solutions for the TTS Streaming Service.

## Installation Issues

### Python Version Errors

**Error**: `Cython.Compiler.Errors.CompileError: spacy/matcher/matcher.pyx`

**Cause**: Python 3.9 is not compatible with the TTS library due to Cython/spacy compilation issues.

**Solution**:
```bash
# Check your Python version
python --version

# If 3.9.x, upgrade to 3.10 or 3.11

# Ubuntu/Debian:
sudo apt-get install python3.10 python3.10-venv
python3.10 -m venv venv
source venv/bin/activate

# macOS:
brew install python@3.11
python3.11 -m venv venv
source venv/bin/activate

# Windows:
# Download Python 3.10 or 3.11 from python.org
# Then create venv with the new Python version

# Reinstall dependencies
pip install -r requirements.txt
```

### PyTorch Installation Issues

**Error**: `torch` or `torchaudio` installation fails

**Solution**:
```bash
# Install PyTorch separately BEFORE other dependencies

# For GPU (CUDA 12.1):
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121

# For CPU only:
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu

# Then install other dependencies:
pip install -r requirements.txt
```

### NumPy Version Conflicts

**Error**: `numpy` version conflicts with TTS

**Solution**:
```bash
# Install specific numpy version
pip install "numpy>=1.24.0,<2.0.0"

# Then reinstall TTS
pip install --force-reinstall TTS>=0.22.0
```

### System Dependencies Missing

**Error**: `libsndfile` or `ffmpeg` not found

**Solution**:
```bash
# Ubuntu/Debian:
sudo apt-get update
sudo apt-get install -y libsndfile1 ffmpeg

# macOS:
brew install libsndfile ffmpeg

# Windows:
# Download ffmpeg from https://ffmpeg.org/download.html
# Add to PATH
```

## Runtime Issues

### GPU Not Detected

**Error**: Service runs but uses CPU instead of GPU

**Check GPU**:
```bash
# Check NVIDIA driver
nvidia-smi

# Check CUDA in Python
python -c "import torch; print(torch.cuda.is_available())"
```

**Solution**:
```bash
# If false, reinstall PyTorch with correct CUDA version
pip uninstall torch torchaudio
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121

# Verify CUDA version matches your driver
nvidia-smi  # Check CUDA Version in output
```

### Model Download Fails

**Error**: Cannot download XTTS v2 model

**Solution**:
```bash
# Check internet connection
curl -I https://huggingface.co

# Set HuggingFace cache directory
export HF_HOME=./models

# Try manual download
python scripts/download_models.py

# If still fails, check disk space
df -h

# Or download manually from HuggingFace
# https://huggingface.co/coqui/XTTS-v2
```

### Port Already in Use

**Error**: `Address already in use` on port 8000

**Solution**:
```bash
# Find process using port
lsof -i :8000  # Linux/macOS
netstat -ano | findstr :8000  # Windows

# Kill the process or use different port
python -m uvicorn src.main:app --port 8001
```

### Out of Memory (GPU)

**Error**: `CUDA out of memory`

**Solution**:
```bash
# Reduce concurrent connections in .env
MAX_CONNECTIONS=2

# Disable FP16 if needed
USE_FP16=false

# Or use CPU mode
USE_GPU=false

# Restart service
```

### Out of Memory (CPU)

**Error**: System runs out of RAM

**Solution**:
```bash
# Reduce concurrent connections
MAX_CONNECTIONS=1

# Reduce buffer size
BUFFER_SIZE=2

# Close other applications
# Or add more RAM
```

## Docker Issues

### NVIDIA Runtime Not Found

**Error**: `could not select device driver "" with capabilities: [[gpu]]`

**Solution**:
```bash
# Install NVIDIA Container Toolkit
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list

sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo systemctl restart docker

# Verify
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi
```

### Docker Build Fails

**Error**: Build fails during dependency installation

**Solution**:
```bash
# Clear Docker cache
docker system prune -a

# Rebuild with no cache
docker-compose build --no-cache

# Check disk space
df -h

# If still fails, build with more memory
docker-compose build --memory=8g
```

### Container Exits Immediately

**Error**: Container starts then exits

**Check logs**:
```bash
docker-compose logs tts-service

# Common causes:
# 1. Model download failed - check internet
# 2. GPU not accessible - check nvidia-smi
# 3. Port conflict - change port in docker-compose.yml
```

## API Issues

### WebSocket Connection Fails

**Error**: Cannot connect to WebSocket

**Solution**:
```bash
# Check if service is running
curl http://localhost:8000/health

# Check WebSocket endpoint
wscat -c ws://localhost:8000/ws/tts

# If using proxy, ensure WebSocket upgrade is enabled
# nginx example:
# proxy_http_version 1.1;
# proxy_set_header Upgrade $http_upgrade;
# proxy_set_header Connection "upgrade";
```

### Audio Quality Issues

**Error**: Audio sounds distorted or choppy

**Solution**:
```bash
# Increase chunk size in .env
CHUNK_SIZE_MS=80

# Increase buffer size
BUFFER_SIZE=10

# Check sample rate matches client
SAMPLE_RATE=24000

# Restart service
```

### Voice Cloning Fails

**Error**: Custom voice doesn't work

**Solution**:
```bash
# Check audio file format
file your_audio.wav

# Should be: WAV, 16-bit, mono or stereo

# Check duration (1-30 seconds recommended)
ffprobe -i your_audio.wav -show_entries format=duration

# Convert if needed
ffmpeg -i input.mp3 -ar 24000 -ac 1 -sample_fmt s16 output.wav

# Then upload again
```

## Performance Issues

### Slow Inference

**Issue**: Audio generation is very slow

**Solutions**:
```bash
# 1. Enable GPU
USE_GPU=true

# 2. Enable FP16
USE_FP16=true

# 3. Check GPU utilization
nvidia-smi -l 1

# 4. Reduce concurrent connections
MAX_CONNECTIONS=5

# 5. Pre-download models
python scripts/download_models.py
```

### High Memory Usage

**Issue**: Service uses too much memory

**Solutions**:
```bash
# 1. Limit voice cache
MAX_VOICE_SAMPLES=5

# 2. Reduce buffer size
BUFFER_SIZE=3

# 3. Limit connections
MAX_CONNECTIONS=3

# 4. Monitor memory
docker stats tts-service
```

## Development Issues

### Import Errors

**Error**: `ModuleNotFoundError`

**Solution**:
```bash
# Ensure venv is activated
which python  # Should show venv path

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Check Python path
python -c "import sys; print(sys.path)"
```

### Hot Reload Not Working

**Issue**: Changes don't trigger reload

**Solution**:
```bash
# Ensure --reload flag is used
python -m uvicorn src.main:app --reload

# Check file is being watched
# Restart manually if needed
```

### Tests Fail

**Error**: pytest fails

**Solution**:
```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov

# Run with verbose output
pytest tests/ -v -s

# Check if service is running (for integration tests)
curl http://localhost:8000/health
```

## Getting More Help

1. **Check Logs**:
   ```bash
   # Docker
   docker-compose logs -f tts-service
   
   # Local
   tail -f logs/tts_service_*.log
   ```

2. **Enable Debug Logging**:
   ```bash
   # In .env
   LOG_LEVEL=DEBUG
   ```

3. **Check Service Status**:
   ```bash
   curl http://localhost:8000/status
   ```

4. **Verify GPU**:
   ```bash
   nvidia-smi
   python -c "import torch; print(torch.cuda.is_available())"
   ```

5. **Check Documentation**:
   - [README.md](README.md) - Main documentation
   - [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) - Deployment details
   - [API_SPECIFICATION.md](API_SPECIFICATION.md) - API reference

## Still Having Issues?

1. Check if your issue is listed above
2. Review the error message carefully
3. Check logs for more details
4. Verify all prerequisites are met
5. Try with a fresh virtual environment
6. Open an issue on GitHub with:
   - Error message
   - Python version
   - OS and version
   - GPU model (if applicable)
   - Steps to reproduce