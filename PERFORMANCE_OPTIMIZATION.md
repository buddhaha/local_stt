# Performance Optimization Guide for Live Transcription

## Current Optimizations Applied

### ✅ Completed Optimizations

1. **Buffer Duration Reduced**: 2s → 1s (50% faster response)
   - Location: `src/websocket_server.py` line 433
   - Impact: Transcription starts after 1 second instead of 2

2. **Whisper Model Changed**: medium → tiny (5-10x faster)
   - Location: `src/config.py` line 26
   - Impact: Much faster inference, slightly lower accuracy

3. **GPU Enabled**: Already configured
   - Location: `src/config.py` line 54-55
   - FP16 enabled for faster GPU processing

## Performance Comparison

| Configuration | Latency | Accuracy | Best For |
|--------------|---------|----------|----------|
| **Current (tiny + 1s buffer)** | **0.5-1.5s** | ⭐⭐ Basic | **Real-time chat** |
| Previous (medium + 2s buffer) | 3-5s | ⭐⭐⭐⭐⭐ Excellent | High accuracy |
| base + 1s buffer | 1-2s | ⭐⭐⭐ Good | Balanced |
| small + 1s buffer | 1.5-2.5s | ⭐⭐⭐⭐ Better | Quality focus |

## To Apply Changes

**RESTART THE SERVER:**

```bash
# Stop current server (Ctrl+C)
# Then restart:
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

The changes will take effect immediately after restart.

## Expected Performance on DGX Spark

With NVIDIA GPU acceleration on DGX Spark:

- **Tiny model**: 0.5-1.5 seconds latency
- **Base model**: 1-2 seconds latency  
- **Small model**: 1.5-2.5 seconds latency

## Further Optimizations (If Needed)

### 1. Reduce Buffer Duration Even More

Edit `src/websocket_server.py` line 433:

```python
self.buffer_duration = 0.5  # 500ms - very aggressive
```

⚠️ **Warning**: Too short may cause incomplete words

### 2. Increase Audio Chunk Size

Edit `static/js/app.js` line 774 (in setupAudioProcessing):

```javascript
const bufferSize = 8192;  // Larger chunks = less overhead
```

### 3. Use Faster Whisper (Alternative Library)

Consider using `faster-whisper` library instead of `openai-whisper`:
- 4x faster inference
- Lower memory usage
- Same accuracy

Install:
```bash
pip install faster-whisper
```

### 4. Batch Processing (Advanced)

Process multiple audio chunks in parallel:
- Requires code modifications
- Can reduce latency by 20-30%

### 5. Model Quantization

Use INT8 quantized models:
- 2-3x faster
- Minimal accuracy loss
- Requires model conversion

## Monitoring Performance

### Check GPU Usage

```bash
nvidia-smi -l 1
```

Look for:
- GPU utilization > 80% (good)
- Memory usage
- Temperature

### Check Server Logs

Look for transcription timing:
```
INFO: Transcribed for client_id: 'text...' (took 0.8s)
```

### Browser Console

Check WebSocket message timing:
```javascript
console.time('transcription');
// ... wait for transcript ...
console.timeEnd('transcription');
```

## Troubleshooting Slow Performance

### Issue: Still slow after optimization

**Check:**
1. Is GPU being used? Check server logs for "cuda" device
2. Is model loaded? First transcription is always slower
3. Network latency? Test on localhost
4. CPU bottleneck? Check CPU usage

**Solutions:**
```bash
# Verify GPU is available
python -c "import torch; print(torch.cuda.is_available())"

# Check CUDA version
nvidia-smi

# Monitor system resources
htop
```

### Issue: Poor accuracy with tiny model

**Solution**: Use base model instead:

Edit `src/config.py` line 26:
```python
default="base",  # Better accuracy, still fast
```

### Issue: Choppy audio visualization

**Solution**: This is normal and doesn't affect transcription quality.

## Recommended Settings by Use Case

### Real-time Chat/Conversation
```python
whisper_model = "tiny"
buffer_duration = 1.0
```

### Live Subtitles/Captions
```python
whisper_model = "base"
buffer_duration = 1.5
```

### High-Quality Transcription
```python
whisper_model = "small"
buffer_duration = 2.0
```

### Maximum Accuracy (Slower)
```python
whisper_model = "medium"
buffer_duration = 2.0
```

## Current Configuration Summary

```python
# src/config.py
whisper_model = "tiny"          # Fastest model
use_gpu = True                  # GPU acceleration
use_fp16 = True                 # Fast GPU processing

# src/websocket_server.py
buffer_duration = 1.0           # 1 second buffer
sample_rate = 16000             # Optimal for Whisper
```

## Performance Metrics to Track

1. **End-to-end latency**: Time from speech to text display
2. **Model inference time**: Time for Whisper to process audio
3. **Network latency**: WebSocket round-trip time
4. **GPU utilization**: Should be high during transcription
5. **Accuracy**: Word Error Rate (WER)

---

**Made with Bob** 🤖