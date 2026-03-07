# Web Frontend Guide

## Overview

The Voice AI Platform provides a modern, user-friendly web interface for interacting with the TTS and STT services. Access it by navigating to `http://localhost:8000` in your web browser.

## Features

### 🔊 Text-to-Speech (TTS)

Convert text to natural-sounding speech with voice cloning support.

**Features:**
- Real-time text-to-speech generation
- Multiple language support (15+ languages)
- Custom voice selection
- Character counter (5000 char limit)
- Audio playback controls
- Download generated audio as WAV

**How to Use:**
1. Navigate to the "Text to Speech" tab
2. Enter or paste your text (up to 5000 characters)
3. Select a voice (default or custom)
4. Choose the target language
5. Click "Generate Speech"
6. Listen to the generated audio
7. Download if needed

**Supported Languages:**
- English, Spanish, French, German, Italian
- Portuguese, Polish, Turkish, Russian, Dutch
- Czech, Arabic, Chinese, Japanese, Korean

### 🎤 Speech-to-Text (STT)

Transcribe audio files to text with automatic language detection.

**Features:**
- Audio file transcription
- Automatic language detection
- Manual language selection
- Translation to English
- Timestamped segments
- Copy transcript to clipboard

**How to Use:**
1. Navigate to the "Speech to Text" tab
2. Click "Choose Audio File" and select your audio
3. (Optional) Select language or use auto-detect
4. Choose task: Transcribe or Translate to English
5. Click "Transcribe Audio"
6. View results with detected language and duration
7. Copy transcript to clipboard if needed

**Supported Audio Formats:**
- WAV, MP3, FLAC, M4A, OGG
- Any format supported by FFmpeg

**Language Detection:**
- Click "Detect Language" to identify the audio language
- Confidence score provided
- Auto-selects detected language for transcription

### 👤 Voice Cloning

Create custom voices from audio samples for personalized TTS.

**Features:**
- Upload voice samples (6-10 seconds recommended)
- Manage custom voices
- Use custom voices in TTS
- Delete unwanted voices

**How to Use:**
1. Navigate to the "Voice Cloning" tab
2. Enter a unique voice name (letters, numbers, hyphens, underscores only)
3. Add optional description
4. Click "Choose Audio File" and select clear speech sample
5. Click "Upload Voice"
6. Wait for processing
7. Use the custom voice in the TTS tab

**Best Practices:**
- Use 6-10 seconds of clear, high-quality speech
- Avoid background noise
- Single speaker only
- Natural speaking pace
- Good microphone quality

**Voice Management:**
- View all custom voices in the list
- See voice details (duration, sample rate)
- Delete voices you no longer need
- Voices persist across sessions

## Technical Details

### Architecture

```
Frontend (HTML/CSS/JS)
    ↓
FastAPI Backend
    ↓
┌─────────────┬──────────────┐
│   TTS       │     STT      │
│ (XTTS v2)   │  (Whisper)   │
└─────────────┴──────────────┘
```

### API Endpoints Used

**TTS:**
- `WebSocket /ws/tts` - Streaming TTS generation
- `GET /api/voices` - List voices
- `POST /api/voices` - Upload voice
- `DELETE /api/voices/{id}` - Delete voice

**STT:**
- `POST /api/stt/transcribe` - Transcribe audio
- `POST /api/stt/detect-language` - Detect language

**Status:**
- `GET /health` - Health check
- `GET /status` - Detailed status
- `GET /metrics` - Service metrics

### WebSocket Protocol (TTS)

**Client → Server:**
```json
// Configuration
{
  "type": "config",
  "voice_id": "default",
  "language": "en",
  "streaming_mode": "sentence"
}

// Text input
{
  "type": "text",
  "text": "Hello world"
}

// End signal
{
  "type": "end"
}
```

**Server → Client:**
```json
// Status update
{
  "type": "status",
  "message": "Processing..."
}

// Audio chunk (binary)
Blob (audio/wav)

// Completion
{
  "type": "complete",
  "message": "Generation complete"
}

// Error
{
  "type": "error",
  "message": "Error description"
}
```

## Browser Compatibility

**Recommended Browsers:**
- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

**Required Features:**
- WebSocket support
- File API
- Audio API
- Fetch API
- ES6+ JavaScript

## Troubleshooting

### Connection Issues

**Problem:** "Connection Error" status
**Solution:**
1. Check if backend is running: `curl http://localhost:8000/health`
2. Verify port 8000 is not blocked
3. Check browser console for errors

### TTS Not Working

**Problem:** No audio generated
**Solution:**
1. Check text length (max 5000 chars)
2. Verify TTS model is loaded: `curl http://localhost:8000/status`
3. Check browser console for WebSocket errors
4. Try with default voice first

### STT Not Working

**Problem:** Transcription fails
**Solution:**
1. Verify audio file format is supported
2. Check file size (large files take longer)
3. Ensure STT model is loaded
4. Try with shorter audio first

### Voice Upload Fails

**Problem:** Custom voice upload error
**Solution:**
1. Use valid voice name (alphanumeric, hyphens, underscores)
2. Ensure audio is 6-10 seconds
3. Use clear, single-speaker audio
4. Check audio format (WAV, MP3, FLAC)

### Audio Playback Issues

**Problem:** Generated audio won't play
**Solution:**
1. Check browser audio permissions
2. Try different browser
3. Download and play externally
4. Check browser console for errors

## Performance Tips

### For Best TTS Performance:
- Use shorter text segments (< 1000 chars)
- Default voice is faster than custom voices
- GPU acceleration significantly improves speed
- Sentence mode is faster than word mode

### For Best STT Performance:
- Use high-quality audio (16kHz+ sample rate)
- Shorter files process faster
- Specify language if known (faster than auto-detect)
- Use appropriate Whisper model size

### For Best Voice Cloning:
- 6-10 seconds is optimal
- Clear, noise-free audio
- Natural speaking pace
- Single speaker only

## Security Considerations

### Production Deployment:
1. Enable HTTPS for secure WebSocket (WSS)
2. Add authentication (API keys)
3. Implement rate limiting
4. Validate file uploads
5. Set CORS origins appropriately
6. Use environment variables for secrets

### File Upload Limits:
- Audio files: Recommended < 100MB
- Voice samples: Recommended < 10MB
- Automatic cleanup of temporary files

## Customization

### Styling

Edit `static/css/styles.css` to customize:
- Colors (CSS variables in `:root`)
- Layout and spacing
- Fonts and typography
- Animations

### Functionality

Edit `static/js/app.js` to customize:
- API endpoints
- WebSocket behavior
- UI interactions
- Error handling

### HTML Structure

Edit `static/index.html` to customize:
- Page layout
- Form fields
- Language options
- UI elements

## API Documentation

For detailed API documentation, visit:
- Interactive docs: `http://localhost:8000/docs`
- Alternative docs: `http://localhost:8000/redoc`
- API info: `http://localhost:8000/api`

## Support

For issues or questions:
1. Check logs: `logs/` directory
2. Review API documentation
3. Check service status: `/status` endpoint
4. Verify model loading in startup logs

## Updates and Maintenance

### Updating Models:
```bash
# TTS model
python scripts/download_models.py

# STT model (auto-downloads on first use)
# Or manually specify in .env:
WHISPER_MODEL=base  # tiny, base, small, medium, large
```

### Clearing Cache:
```bash
# Clear voice cache
rm -rf voices/*

# Clear model cache (will re-download)
rm -rf models/*
```

### Monitoring:
- Check `/metrics` endpoint for service metrics
- Monitor logs in `logs/` directory
- Use `/status` for detailed service information

## Examples

### Example 1: Generate Speech
1. Go to TTS tab
2. Enter: "Hello, this is a test of the text to speech system."
3. Select language: English
4. Click Generate Speech
5. Listen and download

### Example 2: Transcribe Audio
1. Go to STT tab
2. Upload an audio file
3. Click Detect Language (optional)
4. Click Transcribe Audio
5. Copy transcript

### Example 3: Create Custom Voice
1. Go to Voice Cloning tab
2. Name: "my_voice"
3. Upload 8-second audio sample
4. Click Upload Voice
5. Go to TTS tab
6. Select "my_voice" from dropdown
7. Generate speech with custom voice

## Conclusion

The Voice AI Platform provides a comprehensive interface for TTS and STT operations. For advanced usage, refer to the API documentation and technical guides.