# Streaming TTS Service - Technical Plan

## Project Overview

Build a low-latency streaming Text-to-Speech service for NVIDIA DGX Spark (ARM64 + NVIDIA GPU) using Coqui XTTS v2 with voice cloning capabilities.

## Architecture Overview

```mermaid
graph TB
    Client[Client Application]
    WS[WebSocket Server FastAPI]
    TTS[TTS Engine Wrapper]
    XTTS[Coqui XTTS v2 Model]
    GPU[NVIDIA GPU]
    
    Client -->|Text Chunks| WS
    WS -->|Audio PCM| Client
    WS -->|Text Queue| TTS
    TTS -->|Audio Chunks| WS
    TTS -->|Inference| XTTS
    XTTS -->|GPU Acceleration| GPU
    
    Client -->|Voice Sample| WS
    WS -->|Reference Audio| TTS
```

## System Components

### 1. TTS Engine Wrapper
**File**: `src/tts_engine.py`

**Responsibilities**:
- Load Coqui XTTS v2 model at startup
- Manage GPU memory and model state
- Handle voice cloning with reference audio
- Generate audio chunks from text input
- Support both streaming modes (word-by-word and sentence-by-sentence)

**Key Features**:
- Singleton pattern for model instance
- Lazy loading with warmup
- Voice embedding cache for cloning
- Configurable chunk size (20-40ms)

### 2. Streaming Audio Generator
**File**: `src/audio_streamer.py`

**Responsibilities**:
- Convert XTTS output to PCM chunks
- Implement buffering and chunking logic
- Handle audio format conversion
- Manage streaming state

**Audio Specifications**:
- Format: 16-bit PCM
- Channels: Mono
- Sample Rate: 24000 Hz
- Chunk Size: 960 samples (40ms at 24kHz)

### 3. WebSocket Server
**File**: `src/websocket_server.py`

**Responsibilities**:
- Handle WebSocket connections
- Manage bidirectional streaming
- Route messages to TTS engine
- Stream audio chunks to clients
- Handle connection lifecycle

**Message Protocol**:
```json
// Client -> Server (Text)
{
  "type": "text",
  "content": "Hello world",
  "mode": "sentence",
  "voice_id": "default"
}

// Client -> Server (Voice Clone)
{
  "type": "voice_clone",
  "audio_data": "base64_encoded_audio",
  "voice_id": "custom_voice_1"
}

// Server -> Client (Audio)
{
  "type": "audio",
  "data": "base64_encoded_pcm",
  "sample_rate": 24000,
  "chunk_index": 0
}

// Server -> Client (Status)
{
  "type": "status",
  "message": "processing",
  "progress": 0.5
}
```

### 4. FastAPI Application
**File**: `src/main.py`

**Endpoints**:
- `GET /health` - Health check
- `GET /status` - Model status and GPU info
- `WS /ws/tts` - Main WebSocket endpoint for streaming
- `POST /api/voices` - Upload reference audio for voice cloning
- `GET /api/voices` - List available voices
- `DELETE /api/voices/{voice_id}` - Remove voice

### 5. Configuration Management
**File**: `src/config.py`

**Configuration Options**:
```python
class Config:
    # Model settings
    MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"
    MODEL_CACHE_DIR = "/app/models"
    
    # Audio settings
    SAMPLE_RATE = 24000
    CHUNK_SIZE_MS = 40
    AUDIO_FORMAT = "pcm16"
    
    # GPU settings
    USE_GPU = True
    GPU_DEVICE = "cuda:0"
    
    # Streaming settings
    MAX_QUEUE_SIZE = 100
    BUFFER_SIZE = 5
    
    # Voice cloning
    VOICE_CACHE_DIR = "/app/voices"
    MAX_VOICE_SAMPLES = 10
```

## Project Structure

```
local_stt/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── README.md
├── TECHNICAL_PLAN.md
├── .dockerignore
├── .gitignore
├── src/
│   ├── __init__.py
│   ├── main.py                 # FastAPI application entry point
│   ├── config.py               # Configuration management
│   ├── tts_engine.py           # XTTS v2 wrapper
│   ├── audio_streamer.py       # Audio chunking and streaming
│   ├── websocket_server.py     # WebSocket handler
│   ├── voice_manager.py        # Voice cloning management
│   └── utils/
│       ├── __init__.py
│       ├── audio_utils.py      # Audio format conversion
│       └── logger.py           # Logging configuration
├── tests/
│   ├── __init__.py
│   ├── test_tts_engine.py
│   └── test_websocket.py
├── examples/
│   ├── client_example.py       # Python WebSocket client
│   └── test_streaming.py       # Test script
└── scripts/
    ├── download_models.py      # Pre-download XTTS models
    └── startup.sh              # Container startup script
```

## Docker Configuration

### Base Image
- **Base**: `nvcr.io/nvidia/pytorch:24.01-py3` (ARM64 compatible)
- **Alternative**: `arm64v8/python:3.10-slim` + manual PyTorch installation

### Dockerfile Key Points
```dockerfile
FROM nvcr.io/nvidia/pytorch:24.01-py3

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libsndfile1 \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
WORKDIR /app
COPY src/ ./src/
COPY scripts/ ./scripts/

# Download models at build time (optional)
RUN python scripts/download_models.py

# Expose ports
EXPOSE 8000

# Startup
CMD ["python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### docker-compose.yml
```yaml
version: '3.8'

services:
  tts-service:
    build: .
    runtime: nvidia
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
      - CUDA_VISIBLE_DEVICES=0
    ports:
      - "8000:8000"
    volumes:
      - ./models:/app/models
      - ./voices:/app/voices
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

## Key Dependencies

```
fastapi>=0.104.0
uvicorn[standard]>=0.24.0
websockets>=12.0
TTS>=0.22.0                    # Coqui TTS
torch>=2.1.0
torchaudio>=2.1.0
numpy>=1.24.0
soundfile>=0.12.0
pydantic>=2.0.0
python-multipart>=0.0.6
aiofiles>=23.0.0
```

## Implementation Strategy

### Phase 1: Core TTS Engine
1. Set up project structure
2. Implement TTS engine wrapper with XTTS v2
3. Test model loading and basic inference
4. Implement audio chunking logic

### Phase 2: Streaming Infrastructure
1. Create WebSocket server with FastAPI
2. Implement bidirectional streaming
3. Add message protocol handling
4. Test with simple client

### Phase 3: Voice Cloning
1. Implement voice manager
2. Add reference audio upload endpoint
3. Create voice embedding cache
4. Test voice cloning functionality

### Phase 4: Streaming Modes
1. Implement sentence-by-sentence mode
2. Implement word-by-word streaming mode
3. Add mode switching logic
4. Optimize buffering for each mode

### Phase 5: Containerization
1. Create Dockerfile for ARM64
2. Set up NVIDIA runtime configuration
3. Create docker-compose.yml
4. Test deployment on DGX Spark

### Phase 6: Testing & Documentation
1. Create example client code
2. Write comprehensive README
3. Document API and WebSocket protocol
4. Add logging and monitoring

## Performance Considerations

### GPU Optimization
- Use mixed precision (FP16) for faster inference
- Batch processing when possible
- Keep model in GPU memory (no swapping)
- Use CUDA streams for async operations

### Streaming Optimization
- Implement double buffering
- Use async/await for non-blocking I/O
- Minimize serialization overhead
- Pre-allocate audio buffers

### Memory Management
- Limit voice embedding cache size
- Implement LRU cache for voices
- Clear old WebSocket connections
- Monitor GPU memory usage

## Testing Strategy

### Unit Tests
- TTS engine initialization
- Audio chunking logic
- Voice cloning functionality
- Configuration loading

### Integration Tests
- WebSocket connection lifecycle
- End-to-end streaming
- Voice cloning workflow
- Error handling

### Performance Tests
- Latency measurements
- Throughput testing
- GPU utilization monitoring
- Memory leak detection

## Monitoring & Logging

### Metrics to Track
- Inference time per chunk
- WebSocket connection count
- GPU memory usage
- Audio buffer sizes
- Error rates

### Logging Levels
- INFO: Connection events, model loading
- DEBUG: Chunk processing, buffer states
- WARNING: Performance issues, retries
- ERROR: Failures, exceptions

## Security Considerations

1. **Input Validation**: Sanitize text input, limit message size
2. **Rate Limiting**: Prevent abuse of WebSocket connections
3. **Authentication**: Add token-based auth for production
4. **Resource Limits**: Cap concurrent connections and voice samples
5. **CORS**: Configure appropriate CORS policies

## Deployment Checklist

- [ ] Build Docker image for ARM64
- [ ] Test NVIDIA runtime access
- [ ] Verify GPU detection in container
- [ ] Test model loading and inference
- [ ] Validate WebSocket connectivity
- [ ] Test voice cloning workflow
- [ ] Monitor resource usage
- [ ] Set up logging and monitoring
- [ ] Document deployment process
- [ ] Create backup and recovery plan

## Future Enhancements

1. **Multi-language Support**: Leverage XTTS v2 multilingual capabilities
2. **Voice Library**: Pre-trained voice embeddings
3. **Batch Processing**: Handle multiple requests efficiently
4. **Caching**: Cache frequently used text-to-speech conversions
5. **Load Balancing**: Multiple GPU instances
6. **Web Client**: HTML/JavaScript demo interface
7. **Metrics Dashboard**: Real-time monitoring UI
8. **API Gateway**: Add authentication and rate limiting

## Risk Mitigation

### Technical Risks
- **ARM64 Compatibility**: Test all dependencies on ARM64 architecture
- **GPU Memory**: Monitor and optimize memory usage
- **Model Size**: XTTS v2 is large, ensure sufficient storage
- **Latency**: Profile and optimize critical paths

### Operational Risks
- **Model Updates**: Version control for models
- **Dependency Changes**: Pin all dependency versions
- **GPU Availability**: Handle GPU failures gracefully
- **Network Issues**: Implement reconnection logic

## Success Criteria

1. ✅ Service runs on NVIDIA DGX Spark (ARM64 + GPU)
2. ✅ XTTS v2 model loads successfully with GPU acceleration
3. ✅ WebSocket streaming works bidirectionally
4. ✅ Voice cloning produces recognizable voices
5. ✅ Both streaming modes (word/sentence) function correctly
6. ✅ Audio output is clear and properly formatted (PCM 16-bit, 24kHz)
7. ✅ Service handles multiple concurrent connections
8. ✅ Docker deployment is reproducible and documented

## Next Steps

After plan approval, switch to Code mode to begin implementation following the phases outlined above.