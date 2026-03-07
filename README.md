# Voice AI Platform - TTS, STT & AI Chat Service

Comprehensive voice AI platform combining Text-to-Speech (TTS), Speech-to-Text (STT), and AI Chat with a modern web interface. Built for NVIDIA DGX Spark (ARM64 + NVIDIA GPU) using Coqui XTTS v2, OpenAI Whisper, and LLM integration.

## 🌟 Features

### Text-to-Speech (TTS)
- ✅ **Real-time Streaming**: Progressive audio output while text is still arriving
- ✅ **Voice Cloning**: Create custom voices from reference audio samples
- ✅ **Dual Streaming Modes**: Word-by-word and sentence-by-sentence processing
- ✅ **Multi-language Support**: 15+ languages including English, Spanish, French, German, etc.
- ✅ **WebSocket API**: Full-duplex bidirectional streaming
- ✅ **GPU Acceleration**: Optimized for NVIDIA GPUs on ARM64 architecture

### Speech-to-Text (STT)
- ✅ **Audio Transcription**: Convert speech to text with high accuracy
- ✅ **Live Transcription**: Real-time speech-to-text from microphone
- ✅ **Language Detection**: Automatic language identification
- ✅ **Translation**: Translate audio to English
- ✅ **Timestamped Segments**: Word-level and segment-level timestamps
- ✅ **Multiple Formats**: Support for WAV, MP3, FLAC, M4A, OGG, and more

### AI Chat (NEW! 🤖)
- ✅ **LLM Integration**: Connect to local NVIDIA DGX Spark LLM inference endpoint
- ✅ **Dual Mode**: Text input (typing) and voice input (speech-to-text)
- ✅ **Real-time Streaming**: LLM responses stream in real-time
- ✅ **Voice Output**: Text-to-speech synthesis for assistant responses
- ✅ **Session Management**: Maintains conversation history with context
- ✅ **OpenAI Compatible**: Works with vLLM, TGI, and other OpenAI-compatible APIs

### Web Interface
- ✅ **Modern UI**: Beautiful, responsive web interface
- ✅ **Five-in-One**: TTS, STT, Live Transcription, Voice Cloning, and AI Chat
- ✅ **Real-time Feedback**: Live status updates and progress indicators
- ✅ **Audio Visualization**: Real-time microphone input visualization
- ✅ **Audio Playback**: Built-in audio player with download capability
- ✅ **Voice Management**: Upload, list, and delete custom voices
- ✅ **Chat Interface**: Integrated chat with text/voice modes and settings

### Infrastructure
- ✅ **Docker Deployment**: Containerized with NVIDIA runtime support
- ✅ **REST API**: Comprehensive API for all features
- ✅ **WebSocket Streaming**: Real-time bidirectional communication
- ✅ **Production Ready**: Health checks, monitoring, error handling, and logging
- ✅ **Scalable**: Designed for high-performance production use

## Quick Start

### Prerequisites

- NVIDIA DGX Spark (ARM64) or compatible system
- Docker 24.0+ with NVIDIA Container Runtime
- NVIDIA Driver 535+ (CUDA 12.x compatible)
- 16GB+ RAM
- 20GB+ free disk space

### 1. Clone Repository

```bash
git clone <repository-url>
cd local_stt

## 🌐 Web Interface

Access the web interface at `http://localhost:8000` after starting the service.

### Features:
- **Text to Speech**: Convert text to natural speech with voice selection
- **Speech to Text**: Transcribe audio files with language detection
- **Live Transcription**: Real-time speech-to-text from microphone
- **Voice Cloning**: Upload audio samples to create custom voices
- **AI Chat**: Interactive chat with LLM in text or voice mode

See [FRONTEND_GUIDE.md](FRONTEND_GUIDE.md) and [AI_CHAT_GUIDE.md](AI_CHAT_GUIDE.md) for detailed usage instructions.

```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env if needed
```

### 3. Build and Run

```bash
# Build Docker image
docker-compose build

# Start service
docker-compose up -d

# Check logs
docker-compose logs -f
```

### 4. Verify Service

```bash
# Health check
curl http://localhost:8000/health

# Service status
curl http://localhost:8000/status
```

## Usage

### WebSocket Streaming

#### Python Client

```python
import asyncio
import websockets
import json

async def tts_example():
    uri = "ws://localhost:8000/ws/tts"
    
    async with websockets.connect(uri) as ws:
        # Send text
        message = {
            "type": "text",
            "content": "Hello, world!",
            "mode": "sentence",
            "voice_id": "default"
        }
        await ws.send(json.dumps(message))
        
        # Receive audio chunks
        while True:
            response = await ws.recv()
            data = json.loads(response)
            
            if data["type"] == "audio":
                # Process audio chunk
                audio_data = data["data"]  # base64 encoded PCM
                print(f"Received chunk {data['chunk_index']}")
            
            elif data["type"] == "status" and data["status"] == "completed":
                break

asyncio.run(tts_example())
```

#### JavaScript Client

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/tts');

ws.onopen = () => {
    ws.send(JSON.stringify({
        type: 'text',
        content: 'Hello from JavaScript!',
        mode: 'sentence',
        voice_id: 'default'
    }));
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    
    if (data.type === 'audio') {
        // Decode and play audio
        const audioData = atob(data.data);
        // ... play audio
    }
};
```

### Voice Cloning

#### Upload Voice Sample

```bash
curl -X POST http://localhost:8000/api/voices \
  -F "voice_id=my_voice" \
  -F "audio_file=@reference_audio.wav" \
  -F "description=My custom voice"
```

#### Use Custom Voice

```python
message = {
    "type": "text",
    "content": "This uses my custom voice!",
    "mode": "sentence",
    "voice_id": "my_voice"
}
```

#### List Voices

```bash
curl http://localhost:8000/api/voices
```

#### Delete Voice

```bash
curl -X DELETE http://localhost:8000/api/voices/my_voice
```

## API Reference

### REST Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/status` | GET | Service status and GPU info |
| `/api/voices` | GET | List available voices |
| `/api/voices` | POST | Upload voice sample |
| `/api/voices/{id}` | DELETE | Delete custom voice |
| `/metrics` | GET | Service metrics |

### WebSocket Messages

#### Client → Server

**Text Synthesis**:
```json
{
  "type": "text",
  "content": "Text to synthesize",
  "mode": "sentence",
  "voice_id": "default",
  "language": "en"
}
```

**Voice Cloning**:
```json
{
  "type": "voice_clone",
  "voice_id": "custom_voice",
  "audio_data": "base64_encoded_audio",
  "format": "wav"
}
```

**Control**:
```json
{
  "type": "control",
  "action": "pause|resume|clear|stop"
}
```

#### Server → Client

**Audio Chunk**:
```json
{
  "type": "audio",
  "data": "base64_encoded_pcm",
  "sample_rate": 24000,
  "chunk_index": 0,
  "timestamp": 1708686000.123
}
```

**Status Update**:
```json
{
  "type": "status",
  "status": "processing|streaming|completed",
  "message": "Status message",
  "progress": 0.5
}
```

**Error**:
```json
{
  "type": "error",
  "code": "ERROR_CODE",
  "message": "Error description"
}
```

## Configuration

### Environment Variables

See `.env.example` for all available configuration options.

Key settings:

```bash
# Model
MODEL_NAME=tts_models/multilingual/multi-dataset/xtts_v2

# GPU
USE_GPU=true
GPU_DEVICE=cuda:0
USE_FP16=true

# Audio
SAMPLE_RATE=24000
CHUNK_SIZE_MS=40

# Server
HOST=0.0.0.0
PORT=8000
LOG_LEVEL=INFO

# Limits
MAX_CONNECTIONS=10
MAX_TEXT_LENGTH=5000
```

## Development

### Local Setup (Without Docker)

#### Prerequisites

- **Python 3.10 or higher** (⚠️ Python 3.9 is NOT supported due to TTS library compilation issues)
- NVIDIA GPU with CUDA support (optional, can run on CPU)
- CUDA Toolkit 12.1+ (if using GPU)
- System dependencies: `libsndfile1`, `ffmpeg`

> **Important**: The Coqui TTS library requires Python 3.10+ due to Cython/spacy compilation requirements. If you're on Python 3.9, please upgrade to Python 3.10 or 3.11.

#### Step 1: Install System Dependencies

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install -y python3.10 python3.10-venv python3-pip
sudo apt-get install -y libsndfile1 ffmpeg git

# Verify Python version
python3.10 --version  # Should be 3.10.x or higher
```

**macOS:**
```bash
# Install Python 3.10 or 3.11
brew install python@3.11 libsndfile ffmpeg

# Verify Python version
python3.11 --version  # Should be 3.11.x

# Note: If you have Python 3.9, you MUST upgrade
```

**Windows:**
- Install Python 3.10+ from [python.org](https://www.python.org/)
- Install ffmpeg from [ffmpeg.org](https://ffmpeg.org/)

#### Step 2: Create Virtual Environment

```bash
# Create virtual environment with Python 3.10+
python3.10 -m venv venv
# or: python3.11 -m venv venv

# Activate virtual environment
# On Linux/macOS:
source venv/bin/activate

# On Windows:
venv\Scripts\activate

# Verify Python version inside venv
python --version  # Should show 3.10.x or 3.11.x
```

#### Step 3: Install Python Dependencies

```bash
# Upgrade pip
pip install --upgrade pip

# Install PyTorch (choose based on your system)
# For CUDA 12.1 (GPU):
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121

# For CPU only:
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu

# Install other dependencies
pip install -r requirements.txt
```

#### Step 4: Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env file
nano .env  # or use your preferred editor

# Key settings for local development:
# MODEL_CACHE_DIR=./models
# VOICE_CACHE_DIR=./voices
# USE_GPU=true  # or false for CPU
# HOST=127.0.0.1
# PORT=8000
```

#### Step 5: Create Required Directories

```bash
mkdir -p models voices logs
```

#### Step 6: Download Models (Optional but Recommended)

```bash
# Pre-download XTTS v2 model to avoid delays on first run
python scripts/download_models.py
```

This will download ~2GB of model files to the `models/` directory.

#### Step 7: Run the Service

```bash
# Run with auto-reload (development)
python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# Or run directly
python -m src.main

# Or with custom settings
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --log-level debug
```

#### Step 8: Verify Service

Open a new terminal and test:

```bash
# Health check
curl http://localhost:8000/health

# Service status
curl http://localhost:8000/status

# API documentation
open http://localhost:8000/docs  # or visit in browser
```

#### Step 9: Test with Example Client

```bash
# In a new terminal (with venv activated)
python examples/test_streaming.py
```

### Local Development Tips

**GPU vs CPU:**
- GPU: Much faster inference (~20x realtime), requires CUDA
- CPU: Slower but works everywhere (~2-5x realtime)
- Set `USE_GPU=false` in `.env` for CPU mode

**Model Caching:**
- First run downloads ~2GB of models
- Models are cached in `MODEL_CACHE_DIR`
- Subsequent runs are much faster

**Memory Requirements:**
- GPU: 4-6GB VRAM for XTTS v2
- CPU: 8-16GB RAM recommended

**Hot Reload:**
- Use `--reload` flag for development
- Changes to Python files auto-restart server
- Model stays loaded between reloads

**Debugging:**
- Set `LOG_LEVEL=DEBUG` in `.env`
- Check `logs/tts_service_*.log` files
- Use FastAPI's interactive docs at `/docs`

### Common Local Setup Issues

**Issue: CUDA not found**
```bash
# Check CUDA installation
nvidia-smi
python -c "import torch; print(torch.cuda.is_available())"

# If false, reinstall PyTorch with correct CUDA version
pip uninstall torch torchaudio
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
```

**Issue: Model download fails**
```bash
# Check internet connection
curl -I https://huggingface.co

# Try manual download
python scripts/download_models.py

# Or set HF_HOME environment variable
export HF_HOME=./models
```

**Issue: Port already in use**
```bash
# Find process using port 8000
lsof -i :8000  # Linux/macOS
netstat -ano | findstr :8000  # Windows

# Use different port
python -m uvicorn src.main:app --port 8001
```

**Issue: Import errors**
```bash
# Ensure venv is activated
which python  # Should show venv path

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov

# Run tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=src --cov-report=html
```

### Code Quality

```bash
# Format code
black src/ tests/

# Lint
flake8 src/ tests/

# Type checking
mypy src/
```

## Deployment

### Docker Compose (Recommended)

```bash
# Start
docker-compose up -d

# Stop
docker-compose down

# View logs
docker-compose logs -f

# Restart
docker-compose restart
```

### Docker Run

```bash
docker run -d \
  --name tts-service \
  --gpus all \
  -p 8000:8000 \
  -v $(pwd)/models:/app/models \
  -v $(pwd)/voices:/app/voices \
  --env-file .env \
  tts-service:latest
```

### Systemd Service

See `DEPLOYMENT_GUIDE.md` for systemd setup instructions.

## Monitoring

### Health Check

```bash
curl http://localhost:8000/health
```

### Service Status

```bash
curl http://localhost:8000/status
```

### Metrics

```bash
curl http://localhost:8000/metrics
```

### Logs

```bash
# Docker Compose
docker-compose logs -f

# Docker
docker logs -f tts-service

# Local files
tail -f logs/tts_service_*.log
```

## Troubleshooting

### GPU Not Detected

```bash
# Check NVIDIA driver
nvidia-smi

# Check Docker GPU access
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi

# Verify NVIDIA runtime
docker info | grep -i runtime
```

### Model Loading Fails

```bash
# Pre-download models
docker run --rm -v $(pwd)/models:/app/models tts-service:latest python scripts/download_models.py

# Check disk space
df -h

# Check permissions
ls -la models/
```

### Connection Issues

```bash
# Check if service is running
curl http://localhost:8000/health

# Check logs
docker-compose logs tts-service

# Test WebSocket
wscat -c ws://localhost:8000/ws/tts
```

## Performance

### Expected Performance

- **Time to First Audio**: < 300ms
- **Chunk Generation**: < 50ms per 40ms chunk
- **GPU Memory**: < 4GB per instance
- **Concurrent Connections**: 10+ per GPU
- **Throughput**: 20x realtime

### Optimization Tips

1. **Use FP16**: Enable mixed precision for faster inference
2. **Adjust Chunk Size**: Balance latency vs overhead
3. **Limit Connections**: Set appropriate `MAX_CONNECTIONS`
4. **Pre-download Models**: Cache models during build
5. **Monitor GPU**: Watch memory usage and utilization

## Documentation

- [Technical Plan](TECHNICAL_PLAN.md) - Architecture and implementation details
- [API Specification](API_SPECIFICATION.md) - Complete API documentation
- [Deployment Guide](DEPLOYMENT_GUIDE.md) - Deployment instructions for DGX Spark
- [Project Summary](PROJECT_SUMMARY.md) - High-level overview

## Examples

- [Python Client](examples/client_example.py) - Full-featured Python client
- [JavaScript Client](examples/client_example.js) - Browser-based client (coming soon)

## License

WTFPL [DO WHAT THE FUCK YOU WANT TO PUBLIC LICENSE]

## Support

For issues and questions:
1. Check the [Troubleshooting](#troubleshooting) section
2. Review [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)
3. Check service logs
4. Open an issue on GitHub

## Acknowledgments

- [Coqui TTS](https://github.com/coqui-ai/TTS) - XTTS v2 model
- [FastAPI](https://fastapi.tiangolo.com/) - Web framework
- [NVIDIA](https://www.nvidia.com/) - GPU acceleration
