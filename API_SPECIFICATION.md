# TTS Streaming Service - API Specification

## Overview

This document describes the WebSocket and REST API for the streaming Text-to-Speech service.

## Base URL

```
http://localhost:8000
```

## REST API Endpoints

### 1. Health Check

**Endpoint**: `GET /health`

**Description**: Check if the service is running

**Response**:
```json
{
  "status": "healthy",
  "timestamp": "2026-02-23T11:20:00Z"
}
```

**Status Codes**:
- `200 OK`: Service is healthy
- `503 Service Unavailable`: Service is not ready

---

### 2. Service Status

**Endpoint**: `GET /status`

**Description**: Get detailed service status including model and GPU information

**Response**:
```json
{
  "status": "ready",
  "model": {
    "name": "xtts_v2",
    "loaded": true,
    "device": "cuda:0"
  },
  "gpu": {
    "available": true,
    "name": "NVIDIA A100",
    "memory_used": "2.5 GB",
    "memory_total": "40 GB"
  },
  "active_connections": 3,
  "voices_loaded": 5
}
```

**Status Codes**:
- `200 OK`: Status retrieved successfully

---

### 3. Upload Voice Sample

**Endpoint**: `POST /api/voices`

**Description**: Upload a reference audio sample for voice cloning

**Request Headers**:
```
Content-Type: multipart/form-data
```

**Request Body**:
```
voice_id: string (required) - Unique identifier for the voice
audio_file: file (required) - Audio file (WAV, MP3, FLAC)
description: string (optional) - Voice description
```

**Response**:
```json
{
  "voice_id": "custom_voice_1",
  "status": "processed",
  "duration": 5.2,
  "sample_rate": 24000,
  "message": "Voice sample uploaded and processed successfully"
}
```

**Status Codes**:
- `201 Created`: Voice sample uploaded successfully
- `400 Bad Request`: Invalid audio file or parameters
- `413 Payload Too Large`: Audio file exceeds size limit
- `500 Internal Server Error`: Processing failed

---

### 4. List Voices

**Endpoint**: `GET /api/voices`

**Description**: List all available voices (default + custom)

**Response**:
```json
{
  "voices": [
    {
      "voice_id": "default",
      "type": "built-in",
      "description": "Default XTTS voice"
    },
    {
      "voice_id": "custom_voice_1",
      "type": "custom",
      "description": "User uploaded voice",
      "created_at": "2026-02-23T10:30:00Z",
      "duration": 5.2
    }
  ],
  "total": 2
}
```

**Status Codes**:
- `200 OK`: Voices retrieved successfully

---

### 5. Delete Voice

**Endpoint**: `DELETE /api/voices/{voice_id}`

**Description**: Delete a custom voice sample

**Path Parameters**:
- `voice_id`: string - Voice identifier to delete

**Response**:
```json
{
  "voice_id": "custom_voice_1",
  "status": "deleted",
  "message": "Voice deleted successfully"
}
```

**Status Codes**:
- `200 OK`: Voice deleted successfully
- `404 Not Found`: Voice not found
- `403 Forbidden`: Cannot delete built-in voices

---

## WebSocket API

### Connection

**Endpoint**: `WS /ws/tts`

**Description**: Establish WebSocket connection for bidirectional streaming

**Connection Example**:
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/tts');
```

---

### Message Protocol

All messages are JSON-formatted strings.

#### Client → Server Messages

##### 1. Text Input (Sentence Mode)

```json
{
  "type": "text",
  "content": "Hello, this is a complete sentence.",
  "mode": "sentence",
  "voice_id": "default",
  "language": "en"
}
```

**Fields**:
- `type`: "text" (required)
- `content`: string (required) - Text to synthesize
- `mode`: "sentence" | "word" (required) - Streaming mode
- `voice_id`: string (optional, default: "default") - Voice to use
- `language`: string (optional, default: "en") - Language code

---

##### 2. Text Input (Word Mode)

```json
{
  "type": "text",
  "content": "Hello",
  "mode": "word",
  "voice_id": "custom_voice_1",
  "is_final": false
}
```

**Fields**:
- `type`: "text" (required)
- `content`: string (required) - Single word or token
- `mode`: "word" (required)
- `voice_id`: string (optional)
- `is_final`: boolean (optional, default: false) - Indicates last word

---

##### 3. Voice Clone Request

```json
{
  "type": "voice_clone",
  "voice_id": "temp_voice_123",
  "audio_data": "base64_encoded_audio_data",
  "format": "wav"
}
```

**Fields**:
- `type`: "voice_clone" (required)
- `voice_id`: string (required) - Identifier for this voice
- `audio_data`: string (required) - Base64-encoded audio
- `format`: "wav" | "mp3" | "flac" (optional, default: "wav")

---

##### 4. Control Messages

**Pause Streaming**:
```json
{
  "type": "control",
  "action": "pause"
}
```

**Resume Streaming**:
```json
{
  "type": "control",
  "action": "resume"
}
```

**Clear Queue**:
```json
{
  "type": "control",
  "action": "clear"
}
```

**Stop and Close**:
```json
{
  "type": "control",
  "action": "stop"
}
```

---

#### Server → Client Messages

##### 1. Audio Chunk

```json
{
  "type": "audio",
  "data": "base64_encoded_pcm_data",
  "sample_rate": 24000,
  "chunk_index": 0,
  "timestamp": 1708686000.123
}
```

**Fields**:
- `type`: "audio" (always)
- `data`: string - Base64-encoded PCM audio (16-bit, mono)
- `sample_rate`: number - Sample rate in Hz
- `chunk_index`: number - Sequential chunk number
- `timestamp`: number - Unix timestamp with milliseconds

---

##### 2. Status Update

```json
{
  "type": "status",
  "status": "processing",
  "message": "Generating audio for text chunk",
  "progress": 0.5,
  "queue_size": 3
}
```

**Status Values**:
- `"connected"`: WebSocket connection established
- `"processing"`: Generating audio
- `"streaming"`: Sending audio chunks
- `"completed"`: All audio sent
- `"paused"`: Streaming paused
- `"error"`: Error occurred

---

##### 3. Voice Clone Response

```json
{
  "type": "voice_clone_response",
  "voice_id": "temp_voice_123",
  "status": "success",
  "message": "Voice cloned successfully"
}
```

**Status Values**:
- `"success"`: Voice cloned successfully
- `"failed"`: Voice cloning failed
- `"processing"`: Voice being processed

---

##### 4. Error Message

```json
{
  "type": "error",
  "code": "INVALID_TEXT",
  "message": "Text content is empty or invalid",
  "details": {
    "field": "content",
    "received": ""
  }
}
```

**Error Codes**:
- `INVALID_TEXT`: Text content is invalid
- `INVALID_VOICE`: Voice ID not found
- `MODEL_ERROR`: TTS model error
- `AUDIO_ERROR`: Audio processing error
- `QUEUE_FULL`: Message queue is full
- `RATE_LIMIT`: Too many requests

---

##### 5. Metrics Update

```json
{
  "type": "metrics",
  "inference_time_ms": 45.2,
  "chunk_size_bytes": 1920,
  "queue_length": 2,
  "gpu_memory_mb": 2500
}
```

---

## Usage Examples

### Example 1: Simple Text-to-Speech (Python)

```python
import asyncio
import websockets
import json
import base64

async def simple_tts():
    uri = "ws://localhost:8000/ws/tts"
    
    async with websockets.connect(uri) as websocket:
        # Send text
        message = {
            "type": "text",
            "content": "Hello, world!",
            "mode": "sentence",
            "voice_id": "default"
        }
        await websocket.send(json.dumps(message))
        
        # Receive audio chunks
        while True:
            response = await websocket.recv()
            data = json.loads(response)
            
            if data["type"] == "audio":
                # Decode and play audio
                pcm_data = base64.b64decode(data["data"])
                # Play pcm_data...
                
            elif data["type"] == "status" and data["status"] == "completed":
                break

asyncio.run(simple_tts())
```

---

### Example 2: Voice Cloning (Python)

```python
import asyncio
import websockets
import json
import base64

async def voice_clone_tts():
    uri = "ws://localhost:8000/ws/tts"
    
    # Read reference audio
    with open("reference_voice.wav", "rb") as f:
        audio_bytes = f.read()
        audio_b64 = base64.b64encode(audio_bytes).decode()
    
    async with websockets.connect(uri) as websocket:
        # Clone voice
        clone_msg = {
            "type": "voice_clone",
            "voice_id": "my_voice",
            "audio_data": audio_b64,
            "format": "wav"
        }
        await websocket.send(json.dumps(clone_msg))
        
        # Wait for clone confirmation
        response = await websocket.recv()
        clone_result = json.loads(response)
        
        if clone_result["status"] == "success":
            # Use cloned voice
            text_msg = {
                "type": "text",
                "content": "This is my cloned voice speaking.",
                "mode": "sentence",
                "voice_id": "my_voice"
            }
            await websocket.send(json.dumps(text_msg))
            
            # Receive audio...

asyncio.run(voice_clone_tts())
```

---

### Example 3: Word-by-Word Streaming (JavaScript)

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/tts');

ws.onopen = () => {
    const words = ['Hello', 'world', 'this', 'is', 'streaming'];
    
    words.forEach((word, index) => {
        const message = {
            type: 'text',
            content: word,
            mode: 'word',
            voice_id: 'default',
            is_final: index === words.length - 1
        };
        ws.send(JSON.stringify(message));
    });
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    
    if (data.type === 'audio') {
        // Decode base64 PCM data
        const pcmData = atob(data.data);
        // Play audio chunk...
    }
};
```

---

## Rate Limiting

- Maximum 100 messages per minute per connection
- Maximum 10 concurrent WebSocket connections per IP
- Maximum voice sample size: 10 MB
- Maximum text length per message: 5000 characters

## Error Handling

All errors follow this format:

```json
{
  "type": "error",
  "code": "ERROR_CODE",
  "message": "Human-readable error message",
  "details": {}
}
```

Common error scenarios:
1. **Connection Errors**: Retry with exponential backoff
2. **Model Errors**: Check model status endpoint
3. **Queue Full**: Wait and retry
4. **Invalid Voice**: List available voices first

## Best Practices

1. **Buffering**: Implement client-side audio buffering (100-200ms)
2. **Reconnection**: Handle disconnections with automatic reconnect
3. **Error Recovery**: Implement retry logic with backoff
4. **Resource Cleanup**: Close connections when done
5. **Monitoring**: Track metrics for performance optimization

## Security Considerations

1. **Authentication**: Add token-based auth in production
2. **Input Validation**: Sanitize all text input
3. **Rate Limiting**: Respect rate limits
4. **CORS**: Configure appropriate CORS policies
5. **TLS**: Use WSS (WebSocket Secure) in production