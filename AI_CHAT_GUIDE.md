# AI Chat Feature Guide

## Overview

The AI Chat feature provides an interactive conversational interface with LLM (Large Language Model) capabilities, supporting both text and voice modes. It connects to a local NVIDIA DGX Spark LLM inference endpoint using an OpenAI-compatible API.

## Features

### 🎯 Core Capabilities
- **Dual Mode Operation**: Switch between text input and voice input seamlessly
- **Real-time Streaming**: LLM responses stream in real-time for immediate feedback
- **Voice Integration**: 
  - Voice input via Speech-to-Text (STT)
  - Voice output via Text-to-Speech (TTS)
  - Automatic voice playback option
- **Session Management**: Maintains conversation history with configurable limits
- **WebSocket Communication**: Bidirectional real-time communication

### 💬 Text Mode
- Type messages directly
- Character counter (up to 2000 characters)
- Enter to send, Shift+Enter for new line
- Real-time response streaming
- Message history with timestamps

### 🎤 Voice Mode
- Click-to-record voice input
- Real-time transcription display
- Automatic message sending after recording
- Optional auto-play for assistant responses
- Voice indicator in message history

## Configuration

### Environment Variables

Add these to your `.env` file:

```bash
# LLM Configuration
LLM_BASE_URL=http://dgx-spark:8000/v1
LLM_MODEL=meta-llama/Llama-3.1-8B-Instruct
LLM_API_KEY=optional-api-key
LLM_TEMPERATURE=0.7
LLM_MAX_TOKENS=2000
LLM_TOP_P=0.9

# Chat Configuration
CHAT_MAX_HISTORY=50
CHAT_SYSTEM_PROMPT=You are a helpful AI assistant. Be concise and friendly.
CHAT_DEFAULT_VOICE=default
CHAT_DEFAULT_LANGUAGE=en
CHAT_AUTO_PLAY=true
```

### Configuration Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `LLM_BASE_URL` | `http://dgx-spark:8000/v1` | OpenAI-compatible API endpoint |
| `LLM_MODEL` | `meta-llama/Llama-3.1-8B-Instruct` | Model identifier |
| `LLM_API_KEY` | `None` | Optional API key for authentication |
| `LLM_TEMPERATURE` | `0.7` | Response randomness (0.0-2.0) |
| `LLM_MAX_TOKENS` | `2000` | Maximum tokens per response |
| `LLM_TOP_P` | `0.9` | Nucleus sampling parameter |
| `CHAT_MAX_HISTORY` | `50` | Maximum messages in history |
| `CHAT_SYSTEM_PROMPT` | Custom | System prompt for assistant behavior |
| `CHAT_DEFAULT_VOICE` | `default` | Default TTS voice |
| `CHAT_DEFAULT_LANGUAGE` | `en` | Default language |
| `CHAT_AUTO_PLAY` | `true` | Auto-play voice responses |

## Usage

### Accessing the Chat Interface

1. **Integrated Tab**: Navigate to the "🤖 AI Chat" tab in the main interface
2. **Standalone Page**: Visit `http://localhost:8000/chat`

### Text Mode Usage

1. Click the "💬 Text" button to activate text mode
2. Type your message in the input field
3. Press Enter or click "Send" to submit
4. Watch the response stream in real-time
5. Use "Clear History" to start a new conversation

### Voice Mode Usage

1. Click the "🎤 Voice" button to activate voice mode
2. Click "Click to speak" to start recording
3. Speak your message clearly
4. Click again to stop recording
5. Your speech will be transcribed and sent automatically
6. The assistant's response will be synthesized to speech (if auto-play is enabled)

### Settings Panel

Customize your chat experience:

- **Voice Selection**: Choose from available TTS voices
- **Language**: Select input/output language
- **Auto-play**: Toggle automatic voice playback
- **System Prompt**: Customize assistant behavior (advanced)

## Architecture

### Backend Components

```
src/
├── llm_client.py          # OpenAI-compatible API client
├── chat_session.py        # Session and history management
├── websocket_server.py    # ChatWebSocketHandler
└── main.py               # WebSocket endpoint registration
```

### Frontend Components

```
static/
├── index.html            # Integrated chat tab
├── chat.html            # Standalone chat page
├── css/
│   ├── styles.css       # Integrated chat styles
│   └── chat.css         # Standalone chat styles
└── js/
    ├── app.js           # Integrated chat client
    └── chat.js          # Standalone chat client
```

### WebSocket Protocol

#### Client → Server Messages

**Initialize Session**
```json
{
  "type": "init",
  "session_id": "optional-session-id",
  "config": {
    "voice_mode": false,
    "voice_id": "default",
    "language": "en",
    "system_prompt": "Custom prompt"
  }
}
```

**Text Message**
```json
{
  "type": "message",
  "content": "Hello, how are you?",
  "mode": "text"
}
```

**Voice Chunk**
```json
{
  "type": "voice_chunk",
  "data": "base64-encoded-audio",
  "sample_rate": 16000
}
```

**Voice End**
```json
{
  "type": "voice_end"
}
```

**Mode Switch**
```json
{
  "type": "mode_switch",
  "mode": "voice"
}
```

**Clear History**
```json
{
  "type": "clear_history"
}
```

#### Server → Client Messages

**Session Initialized**
```json
{
  "type": "session_init",
  "session_id": "uuid-string"
}
```

**Transcription**
```json
{
  "type": "transcription",
  "text": "transcribed text",
  "is_final": true
}
```

**LLM Chunk**
```json
{
  "type": "llm_chunk",
  "content": "response text",
  "chunk_index": 0
}
```

**LLM Complete**
```json
{
  "type": "llm_complete",
  "full_response": "complete response text"
}
```

**Status Update**
```json
{
  "type": "status",
  "message": "Processing..."
}
```

**Error**
```json
{
  "type": "error",
  "message": "Error description"
}
```

## LLM Endpoint Setup

### NVIDIA DGX Spark with vLLM

The chat feature is designed to work with vLLM or TGI (Text Generation Inference) running on NVIDIA DGX Spark.

**Example vLLM Setup:**

```bash
# Install vLLM
pip install vllm

# Start vLLM server
python -m vllm.entrypoints.openai.api_server \
  --model meta-llama/Llama-3.1-8B-Instruct \
  --host 0.0.0.0 \
  --port 8000 \
  --tensor-parallel-size 1
```

**Example TGI Setup:**

```bash
# Using Docker
docker run --gpus all \
  -p 8000:80 \
  -v $PWD/data:/data \
  ghcr.io/huggingface/text-generation-inference:latest \
  --model-id meta-llama/Llama-3.1-8B-Instruct \
  --port 80
```

### Testing the LLM Endpoint

```bash
# Test with curl
curl http://dgx-spark:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "meta-llama/Llama-3.1-8B-Instruct",
    "messages": [{"role": "user", "content": "Hello!"}],
    "stream": true
  }'
```

## Troubleshooting

### Connection Issues

**Problem**: "Failed to connect to LLM endpoint"

**Solutions**:
1. Verify LLM server is running: `curl http://dgx-spark:8000/v1/models`
2. Check network connectivity to DGX Spark
3. Verify `LLM_BASE_URL` in `.env` is correct
4. Check firewall rules

### Voice Mode Issues

**Problem**: Microphone not working

**Solutions**:
1. Grant browser microphone permissions
2. Check browser console for errors
3. Verify HTTPS or localhost (required for microphone access)
4. Test with browser's built-in microphone test

**Problem**: No voice output

**Solutions**:
1. Check "Auto-play" setting is enabled
2. Verify TTS service is running
3. Check browser audio permissions
4. Verify selected voice is available

### Performance Issues

**Problem**: Slow response times

**Solutions**:
1. Reduce `LLM_MAX_TOKENS` for faster responses
2. Increase `LLM_TEMPERATURE` for more diverse but potentially faster responses
3. Check LLM server GPU utilization
4. Consider using a smaller model

**Problem**: High memory usage

**Solutions**:
1. Reduce `CHAT_MAX_HISTORY` to limit stored messages
2. Clear chat history regularly
3. Restart the application periodically

## Best Practices

### For Users

1. **Clear Communication**: Speak clearly in voice mode for better transcription
2. **Concise Messages**: Keep messages focused for better responses
3. **Context Management**: Clear history when switching topics
4. **Mode Selection**: Use text mode for complex queries, voice mode for quick interactions

### For Developers

1. **Error Handling**: Always handle WebSocket disconnections gracefully
2. **Session Management**: Implement session cleanup for inactive sessions
3. **Rate Limiting**: Consider implementing rate limits for production
4. **Monitoring**: Log LLM response times and error rates
5. **Security**: Validate and sanitize all user inputs

## Advanced Features

### Custom System Prompts

Modify the system prompt to change assistant behavior:

```python
# In chat settings
system_prompt = """You are a technical support assistant specializing in 
Python and machine learning. Provide detailed, code-focused answers."""
```

### Multi-turn Conversations

The chat maintains context across multiple turns:

```
User: What is Python?
Assistant: Python is a high-level programming language...

User: How do I install it?
Assistant: To install Python, you can... [remembers we're talking about Python]
```

### Voice Customization

Select different voices for different use cases:
- **Professional**: Clear, neutral voice for business
- **Friendly**: Warm, conversational voice for casual chat
- **Technical**: Precise voice for technical content

## API Reference

### ChatSession Class

```python
class ChatSession:
    def __init__(self, session_id: str, config: dict)
    def add_message(self, role: str, content: str)
    def get_history(self) -> List[dict]
    def clear_history(self)
    def get_messages_for_llm(self) -> List[dict]
```

### LLMClient Class

```python
class LLMClient:
    def __init__(self, base_url: str, model: str, api_key: str = None)
    async def chat_completion_stream(self, messages: List[dict], **kwargs)
    async def chat_completion(self, messages: List[dict], **kwargs)
```

## Performance Metrics

Typical performance on NVIDIA DGX Spark:

- **First Token Latency**: 50-200ms
- **Token Generation**: 20-50 tokens/second
- **Voice Transcription**: <1 second for 5-second audio
- **Voice Synthesis**: <500ms for typical response
- **WebSocket Latency**: <10ms

## Security Considerations

1. **Input Validation**: All user inputs are validated before processing
2. **Rate Limiting**: Consider implementing rate limits in production
3. **Authentication**: Add authentication for production deployments
4. **HTTPS**: Use HTTPS in production for secure WebSocket connections
5. **Content Filtering**: Implement content filtering for inappropriate content

## Future Enhancements

Planned features:
- [ ] Multi-language support
- [ ] Conversation export (JSON, PDF)
- [ ] Voice activity detection (VAD)
- [ ] Custom model selection per session
- [ ] Conversation branching
- [ ] Image input support
- [ ] Code syntax highlighting in responses
- [ ] Conversation search

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review server logs: `tail -f logs/app.log`
3. Test LLM endpoint independently
4. Check WebSocket connection in browser DevTools

## License

This feature is part of the Voice AI Platform and follows the same license terms.