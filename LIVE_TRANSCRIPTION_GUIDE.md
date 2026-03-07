# Live Transcription Guide

## Overview

The Live Transcription feature provides real-time speech-to-text conversion using your microphone. Speak naturally and see your words transcribed in real-time with minimal latency.

## Features

- **Real-time Transcription**: Speech is transcribed as you speak with 1-3 second latency
- **Multi-language Support**: Auto-detect or manually select from 15+ languages
- **Audio Visualization**: Visual feedback showing microphone input levels
- **Transcript Management**: Copy, clear, and manage your transcribed text
- **High Accuracy**: Powered by OpenAI Whisper model

## How to Use

### 1. Access Live Transcription

1. Open the web interface at `http://localhost:8000`
2. Click on the **🎙️ Live Transcription** tab

### 2. Select Language (Optional)

- Choose **Auto-detect** to let the system detect the language automatically
- Or select a specific language from the dropdown for better accuracy

### 3. Start Recording

1. Click the **🎙️ Start Recording** button
2. Allow microphone access when prompted by your browser
3. Wait for the "Recording..." indicator to appear
4. Start speaking into your microphone

### 4. View Transcription

- Your speech will be transcribed in real-time
- Text appears in the transcript box below the audio visualization
- The transcript automatically scrolls as new text is added

### 5. Stop Recording

- Click the **⏹️ Stop Recording** button when finished
- The final transcript will remain visible

### 6. Manage Transcript

- **Copy**: Click **📋 Copy** to copy the transcript to clipboard
- **Clear**: Click **🗑️ Clear** to remove all transcribed text

## Technical Details

### Audio Processing

- **Sample Rate**: 16 kHz (optimized for speech)
- **Format**: 16-bit PCM mono
- **Chunk Size**: ~256ms (4096 samples)
- **Buffer Duration**: 2 seconds before transcription

### Audio Enhancements

The system automatically applies:
- Echo cancellation
- Noise suppression
- Automatic gain control

### Latency

- **Expected Latency**: 1-3 seconds from speech to text
- **Factors Affecting Latency**:
  - Network connection speed
  - Server processing power (GPU vs CPU)
  - Whisper model size (base/small = faster, medium/large = more accurate)

## Supported Languages

- English (en)
- Spanish (es)
- French (fr)
- German (de)
- Italian (it)
- Portuguese (pt)
- Polish (pl)
- Turkish (tr)
- Russian (ru)
- Dutch (nl)
- Czech (cs)
- Arabic (ar)
- Chinese (zh)
- Japanese (ja)
- Korean (ko)

## Browser Compatibility

### Supported Browsers

- ✅ Chrome/Chromium 60+
- ✅ Firefox 55+
- ✅ Safari 11+
- ✅ Edge 79+

### Required Permissions

- **Microphone Access**: Required for audio capture
- **Clipboard Access**: Optional, for copy functionality

## Troubleshooting

### "Microphone access denied"

**Solution**: Grant microphone permission in your browser settings
1. Click the lock icon in the address bar
2. Allow microphone access
3. Refresh the page and try again

### "No microphone found"

**Solution**: 
- Ensure a microphone is connected
- Check system audio settings
- Try a different browser

### "Connection error occurred"

**Solution**:
- Check that the backend service is running
- Verify network connectivity
- Check browser console for detailed errors

### Poor transcription quality

**Solutions**:
- Speak clearly and at a moderate pace
- Reduce background noise
- Position microphone closer to your mouth
- Select the correct language instead of auto-detect
- Ensure good internet connection

### High latency (>5 seconds)

**Solutions**:
- Check server CPU/GPU usage
- Consider using a smaller Whisper model (base/small)
- Verify network latency
- Close other resource-intensive applications

## API Details

### WebSocket Endpoint

```
ws://localhost:8000/ws/stt
```

### Message Protocol

**Client → Server:**

```json
// Configuration
{
  "type": "config",
  "language": "en",
  "sample_rate": 16000
}

// Audio chunk
{
  "type": "audio",
  "data": "base64_encoded_pcm_data",
  "sample_rate": 16000
}

// Stop recording
{
  "type": "stop"
}
```

**Server → Client:**

```json
// Transcript
{
  "type": "transcript",
  "text": "transcribed text",
  "language": "en",
  "is_final": true,
  "timestamp": 1234567890.123
}

// Status update
{
  "type": "status",
  "status": "processing",
  "message": "Processing audio..."
}

// Error
{
  "type": "error",
  "code": "ERROR_CODE",
  "message": "Error description"
}
```

## Performance Tips

### For Best Results

1. **Use a quality microphone**: Better input = better transcription
2. **Minimize background noise**: Find a quiet environment
3. **Speak naturally**: No need to speak slowly or unnaturally
4. **Use GPU acceleration**: Enable GPU on the server for faster processing
5. **Select language**: Manual language selection is faster than auto-detect

### Server Optimization

- Use Whisper **base** or **small** model for lowest latency
- Enable GPU acceleration if available
- Increase buffer size for more stable transcription (at cost of latency)
- Monitor server resources and scale as needed

## Privacy & Security

- **Audio Processing**: All audio is processed on your server
- **No Cloud Services**: No data sent to third-party services
- **Temporary Storage**: Audio chunks are not permanently stored
- **HTTPS Recommended**: Use HTTPS in production for encrypted transmission

## Limitations

- **Continuous Speech**: Works best with continuous speech (not long pauses)
- **Single Speaker**: Optimized for single speaker (no speaker diarization)
- **Language Mixing**: May struggle with mixed-language speech
- **Accents**: Accuracy varies with accents and dialects
- **Technical Terms**: May have difficulty with specialized vocabulary

## Future Enhancements

Potential improvements for future versions:
- Punctuation and capitalization
- Speaker diarization (multiple speakers)
- Custom vocabulary/terminology
- Pause/resume functionality
- Export to various formats (TXT, SRT, VTT)
- Real-time translation

---

**Made with Bob** 🤖