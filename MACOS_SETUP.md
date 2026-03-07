# macOS Local Setup Guide

Special instructions for running the TTS service on macOS (without CUDA/GPU).

## Issues on macOS

1. **No CUDA Support**: macOS doesn't support NVIDIA CUDA
2. **Transformers Version**: TTS library requires specific transformers version
3. **CPU-Only Mode**: Must run in CPU mode

## Quick Fix

### Step 1: Create .env File

```bash
cd local_stt
cp .env.example .env
```

Edit `.env` and set:
```bash
# IMPORTANT: Set to false on macOS (no CUDA support)
USE_GPU=false

# Use relative paths for local development
MODEL_CACHE_DIR=./models
VOICE_CACHE_DIR=./voices
```

### Step 2: Fix Dependencies

The TTS library has specific version requirements. Install in this order:

```bash
# Activate venv
source venv/bin/activate

# 1. Install PyTorch 2.1.2 (IMPORTANT: NOT 2.6+)
pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu

# 2. Install specific transformers version (compatible with TTS)
pip install transformers==4.33.0

# 3. Install TTS library
pip install TTS>=0.22.0

# 4. Install other dependencies
pip install fastapi uvicorn[standard] websockets python-multipart aiofiles
pip install pydantic pydantic-settings python-dotenv httpx
pip install numpy soundfile librosa
```

**Why PyTorch 2.1.2?** PyTorch 2.6+ changed `torch.load()` to use `weights_only=True` by default, which breaks TTS library model loading. Version 2.1.2 is the last stable version compatible with TTS.

### Step 3: Create Directories

```bash
mkdir -p models voices logs
```

### Step 4: Download Models

```bash
python scripts/download_models.py
```

### Step 5: Run Service

```bash
python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

## Complete Setup Script

Save this as `setup_macos.sh`:

```bash
#!/bin/bash
set -e

echo "==================================="
echo "TTS Service - macOS Setup"
echo "==================================="

# Check Python version
python_version=$(python3.11 --version 2>&1 | awk '{print $2}')
echo "Python version: $python_version"

if [[ ! $python_version =~ ^3\.(10|11) ]]; then
    echo "Error: Python 3.10 or 3.11 required"
    echo "Install with: brew install python@3.11"
    exit 1
fi

# Create venv
echo "Creating virtual environment..."
python3.11 -m venv venv
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install PyTorch 2.1.2 (CPU)
echo "Installing PyTorch 2.1.2 (CPU)..."
pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu

# Install specific transformers version
echo "Installing transformers..."
pip install transformers==4.33.0

# Install TTS
echo "Installing TTS library..."
pip install TTS>=0.22.0

# Install other dependencies
echo "Installing other dependencies..."
pip install fastapi uvicorn[standard] websockets python-multipart aiofiles
pip install pydantic pydantic-settings python-dotenv httpx
pip install numpy soundfile librosa

# Create .env
echo "Creating .env file..."
if [ ! -f .env ]; then
    cp .env.example .env
    # Set USE_GPU=false for macOS
    sed -i '' 's/USE_GPU=true/USE_GPU=false/' .env
    echo "✓ .env created with USE_GPU=false"
else
    echo "⚠ .env already exists, please set USE_GPU=false manually"
fi

# Create directories
echo "Creating directories..."
mkdir -p models voices logs

echo ""
echo "==================================="
echo "Setup Complete!"
echo "==================================="
echo ""
echo "Next steps:"
echo "1. Activate venv: source venv/bin/activate"
echo "2. Download models: python scripts/download_models.py"
echo "3. Run service: python -m uvicorn src.main:app --reload"
echo ""
```

Make it executable and run:
```bash
chmod +x setup_macos.sh
./setup_macos.sh
```

## Troubleshooting

### Issue: "CUDA is not available"

**Solution**: Set `USE_GPU=false` in `.env`

```bash
# Edit .env
nano .env

# Change this line:
USE_GPU=false
```

### Issue: "cannot import name 'BeamSearchScorer'"

**Solution**: Install specific transformers version

```bash
pip uninstall transformers
pip install transformers==4.33.0
```

### Issue: "Weights only load failed" or "WeightsUnpickler error"

**Cause**: PyTorch 2.6+ has breaking changes with `weights_only=True` by default

**Solution**: Downgrade to PyTorch 2.1.2

```bash
pip uninstall torch torchaudio
pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu
```

### Issue: Service is slow on CPU

**Expected**: CPU inference is 10-20x slower than GPU

**Tips**:
- Reduce concurrent connections: `MAX_CONNECTIONS=1`
- Use sentence mode (faster than word mode)
- Be patient - first inference takes longer
- Consider using Docker on a machine with GPU for production

### Issue: Model download fails

**Solution**:
```bash
# Set cache directory
export HF_HOME=./models

# Try download again
python scripts/download_models.py

# Or download manually
pip install huggingface-hub
python -c "from huggingface_hub import snapshot_download; snapshot_download('coqui/XTTS-v2', local_dir='./models/xtts-v2')"
```

## Performance Expectations on macOS

| Task | GPU (NVIDIA) | CPU (macOS M1/M2) | CPU (Intel) |
|------|--------------|-------------------|-------------|
| Model Loading | 5-10s | 10-20s | 15-30s |
| First Inference | 1-2s | 5-10s | 10-20s |
| Subsequent | 0.2-0.5s | 2-5s | 5-10s |
| Realtime Factor | 20x | 2-5x | 1-2x |

**Note**: Apple Silicon (M1/M2) performs better than Intel for CPU inference.

## Recommended Settings for macOS

Edit `.env`:
```bash
# GPU (must be false on macOS)
USE_GPU=false

# Reduce connections for CPU
MAX_CONNECTIONS=2

# Reduce buffer for lower latency
BUFFER_SIZE=3

# Use sentence mode (faster)
STREAMING_MODE=sentence

# Paths
MODEL_CACHE_DIR=./models
VOICE_CACHE_DIR=./voices
```

## Testing

```bash
# 1. Start service
python -m uvicorn src.main:app --reload

# 2. In another terminal, test
curl http://localhost:8000/health
curl http://localhost:8000/status

# 3. Run test suite
python examples/test_streaming.py
```

## Production Deployment

For production use, consider:
1. **Docker on Linux with GPU**: Much faster
2. **Cloud GPU instances**: AWS, GCP, Azure
3. **NVIDIA DGX Spark**: Original target platform

macOS is great for development and testing, but production should use GPU acceleration.

## Summary

✅ **Works on macOS**: Yes, in CPU mode
✅ **Performance**: Acceptable for development/testing
✅ **Production**: Use GPU-enabled system
✅ **Setup Time**: 10-15 minutes

For questions, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md)