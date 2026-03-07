# Voice AI Platform - Architecture One-Pager

## 🎯 Executive Summary

A comprehensive voice AI platform combining **Text-to-Speech (TTS)**, **Speech-to-Text (STT)**, and **AI Chat** capabilities with real-time streaming. Built for **NVIDIA DGX Spark** (ARM64 + GPU) with production-ready containerized deployment.

---

## 🏗️ System Architecture

```mermaid
graph TB
    subgraph "Frontend Layer - Browser"
        UI[Web UI - HTML/CSS/JS]
        INDEX[index.html<br/>Main Interface]
        CHAT_UI[chat.html<br/>Chat Interface]
        APP_JS[app.js<br/>TTS/STT/Voice Logic]
        CHAT_JS[chat.js<br/>Chat Client Logic]
    end
    
    subgraph "FastAPI Server - Port 8000"
        STATIC[Static Files Server<br/>/static/*]
        REST[REST API Endpoints<br/>/api/*]
        WS_TTS[WebSocket /ws/tts]
        WS_STT[WebSocket /ws/stt]
        WS_CHAT[WebSocket /ws/chat]
    end
    
    subgraph "Core Engines"
        TTS[TTS Engine<br/>Coqui XTTS v2]
        STT[STT Engine<br/>OpenAI Whisper]
        LLM[LLM Client<br/>OpenAI-Compatible API]
        VOICE[Voice Manager<br/>Cloning & Cache]
        CHAT[Chat Session Manager]
    end
    
    subgraph "Infrastructure - NVIDIA DGX Spark"
        GPU[NVIDIA GPU<br/>CUDA 12.x<br/>FP16 Mixed Precision]
        DOCKER[Docker Container<br/>NVIDIA Runtime]
        STORAGE[Persistent Storage<br/>Models & Voices]
    end
    
    subgraph "External Services"
        LLM_API[LLM Inference Server<br/>vLLM/TGI/OpenAI]
    end
    
    INDEX --> STATIC
    CHAT_UI --> STATIC
    
    UI --> APP_JS
    UI --> CHAT_JS
    
    APP_JS --> REST
    APP_JS --> WS_TTS
    APP_JS --> WS_STT
    
    CHAT_JS --> REST
    CHAT_JS --> WS_CHAT
    
    STATIC --> INDEX
    STATIC --> CHAT_UI
    STATIC --> APP_JS
    STATIC --> CHAT_JS
    
    WS_TTS --> TTS
    WS_STT --> STT
    WS_CHAT --> CHAT
    
    REST --> VOICE
    TTS --> VOICE
    
    CHAT --> STT
    CHAT --> LLM
    CHAT --> TTS
    
    LLM --> LLM_API
    
    TTS --> GPU
    STT --> GPU
    
    TTS --> STORAGE
    STT --> STORAGE
    VOICE --> STORAGE
    
    GPU --> DOCKER
    STORAGE --> DOCKER
```

---

## 🧩 Component Architecture

### **1. Text-to-Speech (TTS) Pipeline**

```mermaid
sequenceDiagram
    participant Client
    participant WebSocket
    participant TTS Engine
    participant XTTS Model
    participant GPU
    
    Client->>WebSocket: Connect /ws/tts
    Client->>WebSocket: Send text + voice_id
    WebSocket->>TTS Engine: Process text
    TTS Engine->>XTTS Model: Generate audio
    XTTS Model->>GPU: Neural synthesis
    GPU-->>XTTS Model: Audio tensors
    XTTS Model-->>TTS Engine: Raw audio
    TTS Engine->>TTS Engine: Chunk into 40ms PCM
    loop Stream chunks
        TTS Engine-->>WebSocket: Audio chunk (base64)
        WebSocket-->>Client: PCM 16-bit 24kHz
    end
    TTS Engine-->>WebSocket: Status: completed
    WebSocket-->>Client: Done
```

**Technology Stack:**
- **Model**: Coqui XTTS v2 (multilingual, voice cloning)
- **Framework**: PyTorch 2.1.2
- **Audio Format**: PCM 16-bit, Mono, 24kHz
- **Chunk Size**: 40ms (960 samples)
- **Streaming Modes**: Sentence-by-sentence, Word-by-word

---

### **2. Speech-to-Text (STT) Pipeline**

```mermaid
sequenceDiagram
    participant Client
    participant WebSocket
    participant STT Engine
    participant Whisper Model
    participant GPU
    
    Client->>WebSocket: Connect /ws/stt
    Client->>WebSocket: Send audio data
    WebSocket->>STT Engine: Buffer audio
    STT Engine->>Whisper Model: Transcribe
    Whisper Model->>GPU: Inference
    GPU-->>Whisper Model: Transcription
    Whisper Model-->>STT Engine: Text + timestamps
    STT Engine-->>WebSocket: Transcription result
    WebSocket-->>Client: JSON response
```

**Technology Stack:**
- **Model**: OpenAI Whisper (tiny/base/small/medium/large)
- **Framework**: PyTorch 2.1.2
- **Features**: Language detection, translation, timestamps
- **Input Formats**: WAV, MP3, FLAC, M4A, OGG
- **Default Model**: Tiny (fastest, lowest latency)

---

### **3. AI Chat Pipeline**

```mermaid
sequenceDiagram
    participant Client
    participant WebSocket
    participant Chat Session
    participant STT Engine
    participant LLM Client
    participant TTS Engine
    participant External LLM
    
    Client->>WebSocket: Connect /ws/chat
    WebSocket->>Chat Session: Create session
    
    alt Voice Input
        Client->>WebSocket: Audio data
        WebSocket->>STT Engine: Transcribe
        STT Engine-->>Chat Session: User text
    else Text Input
        Client->>WebSocket: Text message
        WebSocket->>Chat Session: User text
    end
    
    Chat Session->>Chat Session: Add to history
    Chat Session->>LLM Client: Send messages
    LLM Client->>External LLM: POST /v1/chat/completions
    
    loop Stream response
        External LLM-->>LLM Client: Token chunk
        LLM Client-->>Chat Session: Text chunk
        Chat Session-->>WebSocket: Text chunk
        WebSocket-->>Client: Display text
    end
    
    opt Voice Output Enabled
        Chat Session->>TTS Engine: Synthesize response
        loop Stream audio
            TTS Engine-->>WebSocket: Audio chunk
            WebSocket-->>Client: Play audio
        end
    end
```

**Technology Stack:**
- **LLM Integration**: OpenAI-compatible API (vLLM, TGI, OpenAI)
- **Default Model**: meta-llama/Llama-3-8b-chat
- **Session Management**: In-memory with timeout (1 hour)
- **Max History**: 50 messages per session
- **Streaming**: Real-time token streaming

---

## 🔧 Technology Stack

### **Core Technologies**

| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| **Language** | Python | 3.10+ | Application runtime |
| **Web Framework** | FastAPI | 0.104.0+ | REST API & WebSocket server |
| **ASGI Server** | Uvicorn | 0.24.0+ | Production server |
| **Deep Learning** | PyTorch | 2.1.2 | Model inference |
| **TTS Model** | Coqui XTTS v2 | 0.22.0+ | Voice synthesis |
| **STT Model** | OpenAI Whisper | Latest | Speech recognition |
| **Audio Processing** | soundfile, librosa | Latest | Audio I/O & manipulation |
| **HTTP Client** | httpx | 0.25.0+ | Async LLM API calls |
| **WebSocket** | websockets | 12.0+ | Real-time streaming |

### **Infrastructure**

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Container** | Docker | Containerization |
| **Runtime** | NVIDIA Container Runtime | GPU access in containers |
| **Orchestration** | Docker Compose | Service management |
| **Hardware** | NVIDIA DGX Spark | ARM64 + NVIDIA GPU |
| **CUDA** | 12.x | GPU acceleration |
| **Compute** | FP16 Mixed Precision | Faster inference |

---

## 📊 Model Details

### **1. TTS Model: Coqui XTTS v2**

| Attribute | Value |
|-----------|-------|
| **Model Name** | `tts_models/multilingual/multi-dataset/xtts_v2` |
| **Size** | ~2GB |
| **Languages** | 15+ (English, Spanish, French, German, etc.) |
| **Features** | Voice cloning, multilingual, streaming |
| **GPU Memory** | ~4GB VRAM |
| **Inference Speed** | 20x realtime (GPU) |
| **Sample Rate** | 24kHz |
| **Location** | `/app/models/` (container) |

### **2. STT Model: OpenAI Whisper**

| Model Size | Parameters | GPU Memory | Speed | Accuracy |
|------------|-----------|------------|-------|----------|
| **tiny** | 39M | ~1GB | Fastest | Good |
| **base** | 74M | ~1GB | Fast | Better |
| **small** | 244M | ~2GB | Medium | Very Good |
| **medium** | 769M | ~5GB | Slow | Excellent |
| **large** | 1550M | ~10GB | Slowest | Best |

**Default**: `tiny` (optimized for low latency)

### **3. LLM: External Inference Server**

| Attribute | Value |
|-----------|-------|
| **API Type** | OpenAI-compatible |
| **Default Endpoint** | `http://dgx-spark:8000` |
| **Default Model** | `meta-llama/Llama-3-8b-chat` |
| **Max Tokens** | 2048 |
| **Temperature** | 0.7 |
| **Streaming** | Yes |
| **Compatible Servers** | vLLM, TGI, OpenAI API |

---
---

## 🎨 Frontend Architecture

### **Web Interface Components**

The platform includes a modern, responsive web interface with five main features:

```
Frontend Structure:
├── index.html              # Main interface (5-in-1 tabs)
│   ├── Tab 1: Text-to-Speech
│   ├── Tab 2: Speech-to-Text
│   ├── Tab 3: Live Transcription
│   ├── Tab 4: Voice Cloning
│   └── Tab 5: AI Chat (link to chat.html)
│
├── chat.html               # Dedicated chat interface
│   ├── Text Mode: Type messages
│   ├── Voice Mode: Record audio
│   ├── Settings: Voice, language, system prompt
│   └── History: Export/clear conversations
│
├── css/
│   ├── styles.css          # Main interface styling
│   └── chat.css            # Chat interface styling
│
└── js/
    ├── app.js              # TTS/STT/Voice logic
    │   ├── WebSocket clients for TTS/STT
    │   ├── Audio recording & playback
    │   ├── Voice management
    │   └── Tab navigation
    │
    └── chat.js             # Chat client logic
        ├── WebSocket client for chat
        ├── Text/voice mode switching
        ├── Message rendering
        ├── Audio recording for voice input
        └── Settings management
```

### **Frontend Technologies**

| Technology | Purpose |
|-----------|---------|
| **HTML5** | Structure & semantic markup |
| **CSS3** | Responsive styling & animations |
| **Vanilla JavaScript** | Client-side logic (no frameworks) |
| **WebSocket API** | Real-time bidirectional communication |
| **MediaRecorder API** | Audio recording from microphone |
| **Web Audio API** | Audio playback & visualization |
| **Fetch API** | REST API calls |
| **LocalStorage** | Settings persistence |

### **Frontend Features**

#### **1. Main Interface (index.html)**
- **5 Tabbed Interface**: TTS, STT, Live Transcription, Voice Cloning, AI Chat
- **Real-time Status**: Connection indicator with health checks
- **Audio Playback**: Built-in player with download capability
- **Voice Selection**: Dropdown for default/custom voices
- **Progress Indicators**: Visual feedback during processing
- **Responsive Design**: Works on desktop, tablet, mobile

#### **2. Chat Interface (chat.html)**
- **Dual Input Modes**: 
  - Text Mode: Type messages with character counter
  - Voice Mode: Record audio with visual feedback
- **Message Display**: 
  - User messages (right-aligned, blue)
  - Assistant messages (left-aligned, gray)
  - Streaming responses with typing indicator
- **Audio Output**: Optional TTS for assistant responses
- **Settings Panel**:
  - Voice selection for TTS
  - Language preference
  - System prompt customization
  - Auto-play voice toggle
- **History Management**: Export/clear conversation history

### **Frontend-Backend Communication**

#### **WebSocket Message Flow**

```mermaid
sequenceDiagram
    participant Browser
    participant app.js/chat.js
    participant WebSocket
    participant FastAPI
    participant Engine
    
    Browser->>app.js/chat.js: User action
    app.js/chat.js->>WebSocket: Connect ws://host/ws/*
    WebSocket->>FastAPI: Establish connection
    FastAPI-->>WebSocket: Connection accepted
    
    app.js/chat.js->>WebSocket: Send JSON message
    WebSocket->>FastAPI: Forward message
    FastAPI->>Engine: Process request
    
    loop Stream response
        Engine-->>FastAPI: Data chunk
        FastAPI-->>WebSocket: JSON response
        WebSocket-->>app.js/chat.js: Receive chunk
        app.js/chat.js-->>Browser: Update UI
    end
```

#### **REST API Calls**

```javascript
// Voice Management
GET  /api/voices          // List voices
POST /api/voices          // Upload voice sample
DELETE /api/voices/{id}   // Delete voice

// Service Status
GET /health               // Health check
GET /status               // Detailed status
```

### **Audio Processing in Browser**

#### **Recording Audio (Voice Input)**
```javascript
// MediaRecorder API
navigator.mediaDevices.getUserMedia({ audio: true })
  → MediaRecorder
  → Capture audio chunks
  → Convert to base64
  → Send via WebSocket
```

#### **Playing Audio (TTS Output)**
```javascript
// Receive base64 PCM from WebSocket
  → Decode base64
  → Create WAV blob with header
  → Create audio URL
  → Play via <audio> element
```

### **Frontend State Management**

```javascript
// Global State (app.js)
- currentAudioBlob: Current TTS audio
- websocket: Active WebSocket connection
- isGenerating: Processing status
- voices: Available voice list

// Chat State (chat.js)
- sessionId: Chat session identifier
- mode: 'text' or 'voice'
- isConnected: WebSocket status
- isRecording: Recording status
- settings: User preferences
- messageHistory: Conversation log
```


## 🚀 Deployment Architecture

### **Docker Container Layout**

```
┌─────────────────────────────────────────────────────────┐
│  Docker Container (tts-service)                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │  FastAPI Application (Port 8000)                  │  │
│  │  ├── Static Files (/static)                       │  │
│  │  ├── REST API (/api/*)                            │  │
│  │  ├── WebSocket TTS (/ws/tts)                      │  │
│  │  ├── WebSocket STT (/ws/stt)                      │  │
│  │  └── WebSocket Chat (/ws/chat)                    │  │
│  └───────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  TTS Engine (Coqui XTTS v2)                       │  │
│  │  ├── Model: /app/models/                          │  │
│  │  ├── Voices: /app/voices/                         │  │
│  │  └── GPU: cuda:0                                  │  │
│  └───────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  STT Engine (Whisper)                             │  │
│  │  ├── Model: /app/models/                          │  │
│  │  └── GPU: cuda:0                                  │  │
│  └───────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  LLM Client (HTTP)                                │  │
│  │  └── External API: http://dgx-spark:8000          │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  NVIDIA DGX Spark (ARM64)                               │
│  ├── NVIDIA GPU (CUDA 12.x)                             │
│  ├── Docker with NVIDIA Runtime                         │
│  └── Persistent Volumes:                                │
│      ├── ./models → /app/models                         │
│      ├── ./voices → /app/voices                         │
│      └── ./logs → /app/logs                             │
└─────────────────────────────────────────────────────────┘
```

### **Service Endpoints**

| Endpoint | Type | Purpose |
|----------|------|---------|
| `http://localhost:8000/` | HTTP | Main web interface (index.html) |
| `http://localhost:8000/static/chat.html` | HTTP | Chat interface |
| `http://localhost:8000/static/css/*` | HTTP | Stylesheets |
| `http://localhost:8000/static/js/*` | HTTP | JavaScript clients |
| `http://localhost:8000/health` | REST | Health check |
| `http://localhost:8000/status` | REST | Service status |
| `http://localhost:8000/api/voices` | REST | Voice management |
| `ws://localhost:8000/ws/tts` | WebSocket | TTS streaming |
| `ws://localhost:8000/ws/stt` | WebSocket | STT streaming |
| `ws://localhost:8000/ws/chat` | WebSocket | AI chat |

---

## 📁 Project Structure

```
local_stt/
├── src/                          # Application source code
│   ├── main.py                   # FastAPI app entry point
│   ├── config.py                 # Configuration management
│   ├── tts_engine.py             # TTS engine (XTTS v2)
│   ├── stt_engine.py             # STT engine (Whisper)
│   ├── llm_client.py             # LLM API client
│   ├── chat_session.py           # Chat session manager
│   ├── websocket_server.py       # WebSocket handlers
│   ├── voice_manager.py          # Voice cloning manager
│   ├── audio_streamer.py         # Audio streaming logic
│   └── utils/                    # Utilities
│       ├── audio_utils.py        # Audio processing
│       └── logger.py             # Logging setup
│
├── static/                       # Frontend web interface
│   ├── index.html                # Main page (5-in-1 tabs)
│   ├── chat.html                 # Dedicated chat interface
│   ├── css/
│   │   ├── styles.css            # Main interface styling
│   │   └── chat.css              # Chat interface styling
│   ├── js/
│   │   ├── app.js                # TTS/STT/Voice client logic
│   │   └── chat.js               # Chat client logic
│   └── assets/                   # Images, icons (if any)
│
├── scripts/                      # Utility scripts
│   ├── download_models.py        # Pre-download models
│   └── startup.sh                # Container startup
│
├── examples/                     # Example clients
│   ├── client_example.py         # Python WebSocket client
│   └── test_streaming.py         # Streaming test
│
├── Dockerfile                    # Container definition
├── docker-compose.yml            # Orchestration config
├── requirements.txt              # Python dependencies
└── .env.example                  # Environment template
```

---

## 🔄 Data Flow

### **TTS Request Flow**
1. Client sends text via WebSocket (`/ws/tts`)
2. Text queued in TTS engine
3. XTTS v2 model generates audio on GPU
4. Audio chunked into 40ms PCM segments
5. Chunks streamed back to client in real-time
6. Client plays audio progressively

### **STT Request Flow**
1. Client sends audio via WebSocket (`/ws/stt`)
2. Audio buffered in STT engine
3. Whisper model transcribes on GPU
4. Transcription with timestamps returned
5. Client displays text result

### **Chat Request Flow**
1. Client connects to chat WebSocket (`/ws/chat`)
2. User input (text or voice) received
3. If voice: STT transcribes to text
4. Text added to conversation history
5. LLM API called with streaming
6. Response tokens streamed to client
7. If voice output enabled: TTS synthesizes response
8. Audio streamed back to client

---

## ⚡ Performance Characteristics

| Metric | Target | Actual |
|--------|--------|--------|
| **TTS First Audio** | < 300ms | ~200ms |
| **TTS Chunk Generation** | < 50ms | ~30ms |
| **TTS Throughput** | 20x realtime | 20-25x |
| **STT Latency (tiny)** | < 500ms | ~300ms |
| **GPU Memory (TTS)** | < 4GB | ~3.5GB |
| **GPU Memory (STT tiny)** | < 1GB | ~800MB |
| **Concurrent Connections** | 10+ | 10-15 |
| **Audio Quality** | 24kHz 16-bit | 24kHz 16-bit |

---

## 🔐 Security & Configuration

### **Environment Variables**

```bash
# Models
MODEL_NAME=tts_models/multilingual/multi-dataset/xtts_v2
WHISPER_MODEL=tiny
MODEL_CACHE_DIR=/app/models

# GPU
USE_GPU=true
GPU_DEVICE=cuda:0
USE_FP16=true

# LLM
LLM_BASE_URL=http://dgx-spark:8000
LLM_MODEL=meta-llama/Llama-3-8b-chat

# Server
HOST=0.0.0.0
PORT=8000
MAX_CONNECTIONS=10

# Audio
SAMPLE_RATE=24000
CHUNK_SIZE_MS=40
```

### **Resource Limits**

- **CPU**: 4 cores
- **Memory**: 16GB
- **GPU**: 1x NVIDIA GPU
- **Max Connections**: 10 concurrent WebSocket
- **Max Text Length**: 5000 characters
- **Rate Limit**: 100 messages/minute

---

## 📈 Monitoring & Health

### **Health Checks**
- **Endpoint**: `GET /health`
- **Interval**: 30 seconds
- **Checks**: Model loaded, GPU accessible, server responsive

### **Metrics**
- Inference time per chunk
- GPU utilization & memory
- Active WebSocket connections
- Queue sizes & processing rates
- Error rates by type

### **Logging**
- **Levels**: DEBUG, INFO, WARNING, ERROR, CRITICAL
- **Location**: `/app/logs/`
- **Rotation**: 10MB max, 3 files

---

## 🎯 Key Features Summary

### **Text-to-Speech**
✅ Real-time streaming (sentence/word modes)  
✅ Voice cloning from audio samples  
✅ 15+ languages supported  
✅ GPU-accelerated (20x realtime)  
✅ Low latency (< 300ms first audio)

### **Speech-to-Text**
✅ Multiple Whisper model sizes  
✅ Language detection & translation  
✅ Timestamped transcriptions  
✅ Multiple audio format support  
✅ Live microphone transcription

### **AI Chat**
✅ OpenAI-compatible LLM integration  
✅ Text and voice input modes  
✅ Real-time streaming responses  
✅ Voice output with TTS  
✅ Session management with history

### **Infrastructure**
✅ Docker containerized  
✅ NVIDIA GPU acceleration  
✅ Production-ready deployment  
✅ Health checks & monitoring  
✅ Scalable architecture

---

## 📚 Documentation

- **[README.md](README.md)** - Quick start & overview
- **[TECHNICAL_PLAN.md](TECHNICAL_PLAN.md)** - Detailed technical specs
- **[PROJECT_SUMMARY.md](PROJECT_SUMMARY.md)** - High-level summary
- **[API_SPECIFICATION.md](API_SPECIFICATION.md)** - Complete API docs
- **[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)** - Deployment instructions
- **[AI_CHAT_GUIDE.md](AI_CHAT_GUIDE.md)** - Chat feature guide
- **[GPU_OPTIMIZATION_GUIDE.md](GPU_OPTIMIZATION_GUIDE.md)** - GPU tuning

---

## 🚀 Quick Start

```bash
# Clone repository
git clone <repository-url>
cd local_stt

# Configure environment
cp .env.example .env

# Build and run
docker-compose up -d

# Access web interface
open http://localhost:8000
```

---

**Built for**: NVIDIA DGX Spark (ARM64 + GPU)  
**Version**: 2.0.0  
**License**: [Your License]  
**Contact**: [Your Contact]

---

## 🚀 How to Run This Project

### **Prerequisites**

#### **Hardware Requirements**
- **Recommended**: NVIDIA DGX Spark (ARM64 + NVIDIA GPU)
- **Alternative**: Any system with NVIDIA GPU (x86_64 or ARM64)
- **Minimum**:
  - CPU: 4+ cores
  - RAM: 16GB+ (8GB minimum for CPU-only mode)
  - GPU: NVIDIA GPU with 6GB+ VRAM (optional but recommended)
  - Storage: 20GB+ free space (for models and Docker images)

#### **Software Requirements**
- **Docker**: Version 24.0 or higher
- **Docker Compose**: Version 2.0 or higher
- **NVIDIA Container Runtime**: For GPU access in Docker
- **NVIDIA Driver**: Version 535+ (CUDA 12.x compatible)
- **Operating System**: Linux (Ubuntu 20.04+, Debian 11+) or macOS

#### **For GPU Support**
```bash
# Check NVIDIA driver
nvidia-smi

# Check Docker GPU access
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi

# Verify NVIDIA runtime
docker info | grep -i runtime
```

#### **For LLM Chat Feature (Optional)**
- Access to an LLM inference server (vLLM, TGI, or OpenAI API)
- Default endpoint: `http://dgx-spark:8000`
- Can be configured in `.env` file

---

### **Quick Start (Docker - Recommended)**

#### **Step 1: Clone Repository**
```bash
git clone <repository-url>
cd local_stt
```

#### **Step 2: Configure Environment**
```bash
# Copy environment template
cp .env.example .env

# Edit configuration (optional)
nano .env
```

**Key settings in `.env`:**
```bash
# GPU Settings
USE_GPU=true              # Set to false for CPU-only mode
GPU_DEVICE=cuda:0         # GPU device ID
USE_FP16=true            # Mixed precision (faster on GPU)

# Models
WHISPER_MODEL=tiny       # tiny/base/small/medium/large
MODEL_CACHE_DIR=./models # Model storage location

# LLM (for AI Chat)
LLM_BASE_URL=http://dgx-spark:8000  # Your LLM endpoint
LLM_MODEL=meta-llama/Llama-3-8b-chat

# Server
HOST=0.0.0.0
PORT=8000
MAX_CONNECTIONS=10
```

#### **Step 3: Build Docker Image**
```bash
docker-compose build
```

**Build time**: ~10-15 minutes (downloads PyTorch, TTS, Whisper)

#### **Step 4: Start Service**
```bash
# Start in background
docker-compose up -d

# Or start with logs visible
docker-compose up
```

**First startup**: ~2-5 minutes (downloads models: ~2GB for XTTS v2, ~75MB for Whisper tiny)

#### **Step 5: Verify Service**
```bash
# Health check
curl http://localhost:8000/health

# Expected response:
# {"status":"healthy","timestamp":1234567890.123}

# Detailed status
curl http://localhost:8000/status

# Expected response includes:
# - TTS model status
# - STT model status  
# - GPU information
# - Service readiness
```

#### **Step 6: Access Web Interface**
Open your browser and navigate to:
- **Main Interface**: http://localhost:8000
- **Chat Interface**: http://localhost:8000/static/chat.html

---

### **Local Development (Without Docker)**

#### **Prerequisites**
- **Python**: 3.10 or 3.11 (⚠️ Python 3.9 NOT supported)
- **System Dependencies**: `libsndfile1`, `ffmpeg`
- **CUDA Toolkit**: 12.1+ (for GPU support)

#### **Step 1: Install System Dependencies**

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install -y python3.10 python3.10-venv python3-pip
sudo apt-get install -y libsndfile1 ffmpeg git
```

**macOS:**
```bash
brew install python@3.11 libsndfile ffmpeg
```

#### **Step 2: Create Virtual Environment**
```bash
# Create venv with Python 3.10+
python3.10 -m venv venv

# Activate
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate     # Windows
```

#### **Step 3: Install PyTorch**
```bash
# For GPU (CUDA 12.1)
pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cu121

# For CPU only
pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu
```

#### **Step 4: Install Dependencies**
```bash
# Upgrade pip
pip install --upgrade pip

# Install other dependencies
pip install -r requirements.txt
```

#### **Step 5: Configure Environment**
```bash
cp .env.example .env
# Edit .env as needed
```

#### **Step 6: Create Directories**
```bash
mkdir -p models voices logs
```

#### **Step 7: Pre-download Models (Optional)**
```bash
# Download models before first run (recommended)
python scripts/download_models.py
```

#### **Step 8: Run Service**
```bash
# Development mode (auto-reload)
python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# Production mode
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --workers 1
```

#### **Step 9: Access Interface**
Open browser: http://localhost:8000

---

### **Usage Examples**

#### **1. Text-to-Speech**
1. Open http://localhost:8000
2. Click "Text to Speech" tab
3. Enter text in the textarea
4. Select voice (default or custom)
5. Click "Generate Speech"
6. Audio plays automatically and can be downloaded

#### **2. Speech-to-Text**
1. Click "Speech to Text" tab
2. Upload an audio file (WAV, MP3, FLAC, etc.)
3. Select language (or auto-detect)
4. Click "Transcribe"
5. View transcription with timestamps

#### **3. Live Transcription**
1. Click "Live Transcription" tab
2. Click "Start Recording"
3. Speak into microphone
4. See real-time transcription
5. Click "Stop Recording" when done

#### **4. Voice Cloning**
1. Click "Voice Cloning" tab
2. Upload 5-30 second audio sample of target voice
3. Enter voice ID (e.g., "john_voice")
4. Click "Upload Voice"
5. Use this voice ID in TTS

#### **5. AI Chat**
1. Click "AI Chat" tab (or visit /static/chat.html)
2. Choose Text or Voice mode
3. **Text Mode**: Type message and press Enter
4. **Voice Mode**: Click microphone, speak, click again to send
5. View streaming responses
6. Enable voice output in settings for TTS responses

---

### **Docker Management**

#### **View Logs**
```bash
# Follow logs
docker-compose logs -f

# View last 100 lines
docker-compose logs --tail=100
```

#### **Restart Service**
```bash
docker-compose restart
```

#### **Stop Service**
```bash
docker-compose down
```

#### **Update Service**
```bash
# Pull latest code
git pull

# Rebuild and restart
docker-compose down
docker-compose build
docker-compose up -d
```

#### **Clean Up**
```bash
# Remove containers and networks
docker-compose down

# Remove volumes (deletes models and voices)
docker-compose down -v

# Remove images
docker rmi tts-service:latest
```

---

### **Troubleshooting**

#### **GPU Not Detected**
```bash
# Check NVIDIA driver
nvidia-smi

# Check Docker GPU access
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi

# Install NVIDIA Container Runtime
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
  sudo tee /etc/apt/sources.list.d/nvidia-docker.list
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo systemctl restart docker
```

#### **Models Not Loading**
```bash
# Pre-download models
docker-compose run --rm tts-service python scripts/download_models.py

# Check disk space
df -h

# Check permissions
ls -la models/ voices/
```

#### **Port Already in Use**
```bash
# Find process using port 8000
lsof -i :8000  # Linux/macOS
netstat -ano | findstr :8000  # Windows

# Change port in docker-compose.yml
ports:
  - "8001:8000"  # Use port 8001 instead
```

#### **Connection Refused**
```bash
# Check if service is running
docker-compose ps

# Check logs for errors
docker-compose logs tts-service

# Restart service
docker-compose restart
```

#### **Out of Memory**
```bash
# Reduce model size in .env
WHISPER_MODEL=tiny  # Use smallest model

# Reduce max connections
MAX_CONNECTIONS=5

# Use CPU mode if GPU memory insufficient
USE_GPU=false
```

#### **LLM Chat Not Working**
```bash
# Check LLM endpoint is accessible
curl http://dgx-spark:8000/v1/models

# Update LLM_BASE_URL in .env
LLM_BASE_URL=http://your-llm-server:8000

# Restart service
docker-compose restart
```

---

### **Performance Optimization**

#### **For Faster TTS**
- Use GPU with FP16: `USE_GPU=true`, `USE_FP16=true`
- Reduce chunk size: `CHUNK_SIZE_MS=20` (lower latency, more overhead)
- Pre-download models to avoid first-run delays

#### **For Faster STT**
- Use smaller Whisper model: `WHISPER_MODEL=tiny` or `base`
- Use GPU: `USE_GPU=true`
- Enable FP16: `USE_FP16=true`

#### **For Better Quality**
- Use larger Whisper model: `WHISPER_MODEL=medium` or `large`
- Increase audio quality: Higher sample rate audio input
- Use longer voice samples for cloning (10-30 seconds)

---

### **Next Steps**

After successfully running the service:

1. **Explore the Web Interface**: Try all five features
2. **Test Voice Cloning**: Upload your own voice samples
3. **Configure LLM**: Set up AI chat with your LLM endpoint
4. **Read Documentation**: Check other guides for advanced features
5. **Integrate**: Use the WebSocket API in your applications

**Additional Documentation:**
- [`README.md`](README.md) - Complete project overview
- [`AI_CHAT_GUIDE.md`](AI_CHAT_GUIDE.md) - AI chat feature details
- [`GPU_OPTIMIZATION_GUIDE.md`](GPU_OPTIMIZATION_GUIDE.md) - GPU tuning
- [`DEPLOYMENT_GUIDE.md`](DEPLOYMENT_GUIDE.md) - Production deployment
- [`API_SPECIFICATION.md`](API_SPECIFICATION.md) - API reference
