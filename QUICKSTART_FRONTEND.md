# Quick Start Guide - Web Frontend

## Prerequisites

Before starting, ensure you have:
1. ✅ Python 3.10 or 3.11 installed
2. ✅ PyTorch 2.1.2 installed (see fix_pytorch.sh)
3. ✅ All dependencies installed from requirements.txt
4. ✅ Models downloaded (TTS and Whisper)

## Installation Steps

### 1. Install Dependencies

```bash
# Activate virtual environment
source venv/bin/activate

# Install PyTorch 2.1.2 (CRITICAL - not 2.6+)
pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu

# Install other dependencies
pip install -r requirements.txt

# Install Whisper for STT
pip install openai-whisper
```

### 2. Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Edit .env for local development
nano .env
```

**Key settings for macOS/local:**
```env
USE_GPU=false
MODEL_CACHE_DIR=./models
VOICE_CACHE_DIR=./voices
WHISPER_MODEL=base
```

### 3. Start the Service

```bash
# Start the server
python -m uvicorn src.main:app --reload

# Or use the startup script
python src/main.py
```

**Expected output:**
```
INFO:     Will watch for changes in these directories: ['/path/to/local_stt']
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [12345] using WatchFiles
INFO:     Started server process [12346]
INFO:     Waiting for application startup.
 > tts_models/multilingual/multi-dataset/xtts_v2 is already downloaded.
 > Using model: xtts
INFO:     Loading Whisper model: base
INFO:     TTS model loaded successfully
INFO:     STT model loaded successfully
INFO:     Application startup complete.
```

### 4. Access the Web Interface

Open your browser and navigate to:
```
http://localhost:8000
```

You should see the **Voice AI Platform** with three tabs:
- 🔊 Text to Speech
- 🎤 Speech to Text
- 👤 Voice Cloning

## Quick Tests

### Test 1: Text-to-Speech

1. Go to the **Text to Speech** tab
2. Enter text: `Hello, this is a test of the text to speech system.`
3. Select language: **English**
4. Click **Generate Speech**
5. Wait for generation (5-10 seconds)
6. Audio player appears - click play
7. Click **Download Audio** to save

**Expected result:** Natural-sounding speech in WAV format

### Test 2: Speech-to-Text

1. Go to the **Speech to Text** tab
2. Click **Choose Audio File**
3. Select an audio file (WAV, MP3, etc.)
4. Click **Detect Language** (optional)
5. Click **Transcribe Audio**
6. Wait for transcription (10-30 seconds depending on file length)
7. View transcript with detected language and duration
8. Click **Copy to Clipboard** to copy text

**Expected result:** Accurate transcription with language detection

### Test 3: Voice Cloning

1. Go to the **Voice Cloning** tab
2. Enter voice name: `test_voice`
3. Add description: `Test custom voice`
4. Click **Choose Audio File**
5. Select 6-10 second audio sample of clear speech
6. Click **Upload Voice**
7. Wait for processing (5-10 seconds)
8. Voice appears in the list below
9. Go back to **Text to Speech** tab
10. Select `test_voice` from dropdown
11. Generate speech with custom voice

**Expected result:** TTS using your custom voice

## Troubleshooting

### Issue: PyTorch Version Error

**Error message:**
```
Weights only load failed. In PyTorch 2.6, we changed the default value...
```

**Solution:**
```bash
source venv/bin/activate
./fix_pytorch.sh
# Or manually:
pip uninstall -y torch torchaudio
pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu
```

### Issue: Connection Error in Browser

**Symptoms:** Red status dot, "Connection Error"

**Solution:**
1. Check server is running: `curl http://localhost:8000/health`
2. Check for errors in terminal
3. Verify port 8000 is not in use: `lsof -i :8000`
4. Restart the server

### Issue: Models Not Loading

**Symptoms:** Service starts but models fail to load

**Solution:**
```bash
# Check status
curl http://localhost:8000/status

# Download models manually
python scripts/download_models.py

# Check model directory
ls -la models/
```

### Issue: STT Not Working

**Symptoms:** Transcription fails or STT model not loaded

**Solution:**
```bash
# Install Whisper
pip install openai-whisper

# Install ffmpeg (required for audio processing)
# macOS:
brew install ffmpeg

# Linux:
sudo apt-get install ffmpeg

# Restart service
```

### Issue: Frontend Not Loading

**Symptoms:** Blank page or 404 error

**Solution:**
1. Check static files exist: `ls -la static/`
2. Verify FastAPI is serving static files
3. Check browser console for errors
4. Try accessing directly: `http://localhost:8000/static/index.html`

## Performance Tips

### For Faster TTS:
- Use shorter text segments (< 500 chars)
- Use default voice (faster than custom)
- Enable GPU if available (set `USE_GPU=true`)

### For Faster STT:
- Use smaller Whisper model: `WHISPER_MODEL=tiny` or `base`
- Specify language instead of auto-detect
- Use shorter audio files

### For Better Quality:
- TTS: Use longer text, custom voices
- STT: Use larger Whisper model (`medium` or `large`)
- Voice cloning: Use 8-10 seconds of clear audio

## Next Steps

1. **Explore Features:**
   - Try different languages
   - Create multiple custom voices
   - Test with various audio formats

2. **Read Documentation:**
   - `FRONTEND_GUIDE.md` - Detailed frontend guide
   - `API_SPECIFICATION.md` - API reference
   - `README.md` - Complete project documentation

3. **Production Deployment:**
   - `DEPLOYMENT_GUIDE.md` - Production setup
   - `docker-compose.yml` - Docker deployment
   - Enable HTTPS and authentication

4. **Development:**
   - Customize frontend: `static/css/styles.css`
   - Add features: `static/js/app.js`
   - Extend backend: `src/main.py`

## Common Commands

```bash
# Start service
python -m uvicorn src.main:app --reload

# Check status
curl http://localhost:8000/status

# View logs
tail -f logs/app.log

# Test API
curl http://localhost:8000/health
curl http://localhost:8000/api/voices

# Stop service
# Press Ctrl+C in terminal

# Clear cache
rm -rf voices/* models/*
```

## Support

If you encounter issues:

1. **Check Logs:**
   ```bash
   tail -f logs/app.log
   ```

2. **Verify Installation:**
   ```bash
   python -c "import torch; print(torch.__version__)"  # Should be 2.1.2
   python -c "import whisper; print('Whisper OK')"
   python -c "from TTS.api import TTS; print('TTS OK')"
   ```

3. **Check Service Status:**
   ```bash
   curl http://localhost:8000/status | jq
   ```

4. **Review Documentation:**
   - `MACOS_SETUP.md` - macOS-specific setup
   - `TROUBLESHOOTING.md` - Common issues
   - `FRONTEND_GUIDE.md` - Frontend details

## Success Checklist

- [ ] Service starts without errors
- [ ] Browser shows "Connected" status (green dot)
- [ ] TTS generates and plays audio
- [ ] STT transcribes audio files
- [ ] Voice cloning uploads and lists voices
- [ ] Custom voices work in TTS
- [ ] Audio download works
- [ ] Transcript copy works

If all items are checked, you're ready to use the Voice AI Platform! 🎉

## What's Next?

- **Experiment:** Try different voices, languages, and audio files
- **Customize:** Modify the frontend to match your needs
- **Integrate:** Use the API in your applications
- **Deploy:** Set up for production use
- **Contribute:** Improve the codebase and documentation

Enjoy your Voice AI Platform! 🚀