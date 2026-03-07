# GPU Optimization Guide for NVIDIA DGX Spark (ARM64)

This guide ensures your Whisper STT model runs on GPU with maximum performance on the NVIDIA DGX Spark.

## 🎯 Current Configuration

Your system is now configured for optimal GPU performance:

### ✅ Enabled Features

1. **GPU Acceleration**: `use_gpu: true` (src/config.py line 54)
2. **FP16 Mixed Precision**: `use_fp16: true` (src/config.py line 62)
3. **Tiny Whisper Model**: `whisper_model: "tiny"` (src/config.py line 26)
4. **CUDA Device**: `gpu_device: "cuda:0"` (src/config.py line 58)

### 📊 Expected Performance

| Configuration | Latency | Accuracy | GPU Usage |
|--------------|---------|----------|-----------|
| **Current (tiny + FP16)** | **0.5-1.5s** | Good | High |
| Base + FP16 | 1-2s | Better | High |
| Small + FP16 | 1.5-2.5s | Very Good | High |
| Medium + FP16 | 3-5s | Excellent | Very High |

## 🔍 Verify GPU is Being Used

### 1. Check Server Startup Logs

When you start the server, you should see:

```bash
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

**Look for these log messages:**

```
INFO: STT Engine initialized with GPU: NVIDIA [GPU Model] (XX.X GB)
INFO: CUDA available: True, FP16 enabled: True
INFO: Whisper model loaded successfully: tiny
```

### 2. Monitor GPU Usage in Real-Time

Open a **second terminal** and run:

```bash
# Watch GPU usage every 1 second
nvidia-smi -l 1
```

**What to look for:**
- **GPU Utilization**: Should spike to 80-100% during transcription
- **Memory Usage**: Should increase when processing audio
- **Process Name**: Should show `python` in the process list
- **Power Usage**: Should increase during inference

### 3. Check GPU from Python

Create a test script `test_gpu.py`:

```python
import torch

print(f"CUDA Available: {torch.cuda.is_available()}")
print(f"CUDA Version: {torch.version.cuda}")
print(f"GPU Count: {torch.cuda.device_count()}")

if torch.cuda.is_available():
    print(f"GPU Name: {torch.cuda.get_device_name(0)}")
    print(f"GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
    print(f"Current Device: {torch.cuda.current_device()}")
```

Run it:
```bash
python test_gpu.py
```

**Expected output:**
```
CUDA Available: True
CUDA Version: 12.x
GPU Count: 1 (or more)
GPU Name: NVIDIA [Your GPU Model]
GPU Memory: XX.X GB
Current Device: 0
```

## 🚀 Performance Optimization Tips

### For Maximum Speed (Current Setup)

```python
# src/config.py
whisper_model = "tiny"      # Fastest
use_gpu = True              # GPU acceleration
use_fp16 = True             # Mixed precision
```

**Result**: 0.5-1.5 seconds latency

### For Better Accuracy

```python
# src/config.py
whisper_model = "base"      # Good balance
use_gpu = True
use_fp16 = True
```

**Result**: 1-2 seconds latency, better accuracy

### For Best Accuracy

```python
# src/config.py
whisper_model = "small"     # High accuracy
use_gpu = True
use_fp16 = True
```

**Result**: 1.5-2.5 seconds latency, very good accuracy

## 🔧 Troubleshooting

### Problem: "CUDA not available"

**Solution 1: Check NVIDIA drivers**
```bash
nvidia-smi
```
If this fails, install NVIDIA drivers:
```bash
# For Ubuntu/Debian
sudo apt-get update
sudo apt-get install nvidia-driver-535

# Reboot
sudo reboot
```

**Solution 2: Reinstall PyTorch with CUDA**
```bash
pip uninstall torch
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

### Problem: "Out of memory" errors

**Solution 1: Use smaller model**
```python
whisper_model = "tiny"  # Uses less GPU memory
```

**Solution 2: Reduce batch size**
```python
# In src/websocket_server.py
self.buffer_duration = 0.5  # Process smaller chunks
```

**Solution 3: Clear GPU cache**
```python
import torch
torch.cuda.empty_cache()
```

### Problem: GPU usage is low (< 50%)

**Possible causes:**
1. **CPU bottleneck**: Audio preprocessing on CPU
2. **I/O bottleneck**: Disk read/write for temp files
3. **Small model**: Tiny model doesn't fully utilize GPU

**Solutions:**
- Use larger model (base or small)
- Increase buffer duration for larger batches
- Use faster storage (SSD/NVMe)

### Problem: Slow on ARM64

**ARM64-specific optimizations:**

1. **Use ARM-optimized PyTorch**:
```bash
pip install torch --index-url https://download.pytorch.org/whl/cu121
```

2. **Enable TensorFloat-32 (TF32)**:
```python
# Add to src/stt_engine.py __init__
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
```

3. **Use CUDA Graphs** (advanced):
```python
# For repeated inference patterns
torch.cuda.set_device(0)
```

## 📈 Benchmark Your Setup

Create `benchmark_stt.py`:

```python
import time
import torch
from src.stt_engine import stt_engine

# Load model
stt_engine.load_model()

# Warm up GPU
for _ in range(3):
    result = stt_engine.transcribe("test_audio.wav")

# Benchmark
times = []
for i in range(10):
    start = time.time()
    result = stt_engine.transcribe("test_audio.wav")
    elapsed = time.time() - start
    times.append(elapsed)
    print(f"Run {i+1}: {elapsed:.3f}s - '{result['text'][:50]}'")

print(f"\nAverage: {sum(times)/len(times):.3f}s")
print(f"Min: {min(times):.3f}s")
print(f"Max: {max(times):.3f}s")
```

Run:
```bash
python benchmark_stt.py
```

## 🎯 Optimal Settings for DGX Spark

Based on NVIDIA DGX Spark specifications:

```python
# src/config.py - Recommended settings

# For real-time transcription (current)
whisper_model = "tiny"
use_gpu = True
use_fp16 = True
buffer_duration = 1.0

# For high-quality transcription
whisper_model = "small"
use_gpu = True
use_fp16 = True
buffer_duration = 2.0

# For maximum quality (batch processing)
whisper_model = "medium"
use_gpu = True
use_fp16 = True
buffer_duration = 3.0
```

## 📊 Monitor Performance

### Real-time GPU monitoring dashboard

```bash
# Install nvtop (optional)
sudo apt-get install nvtop

# Run
nvtop
```

### Log GPU metrics

Add to your application:

```python
import torch

def log_gpu_stats():
    if torch.cuda.is_available():
        memory_allocated = torch.cuda.memory_allocated(0) / 1024**3
        memory_reserved = torch.cuda.memory_reserved(0) / 1024**3
        print(f"GPU Memory: {memory_allocated:.2f}GB allocated, {memory_reserved:.2f}GB reserved")
```

## ✅ Verification Checklist

After restarting the server, verify:

- [ ] Server logs show "GPU: NVIDIA [model name]"
- [ ] Server logs show "CUDA available: True"
- [ ] Server logs show "FP16 enabled: True"
- [ ] `nvidia-smi` shows python process using GPU
- [ ] GPU utilization spikes during transcription
- [ ] Transcription latency is 0.5-1.5 seconds
- [ ] No "CUDA out of memory" errors
- [ ] No "CUDA not available" warnings

## 🔗 Additional Resources

- [PyTorch CUDA Documentation](https://pytorch.org/docs/stable/cuda.html)
- [Whisper GitHub](https://github.com/openai/whisper)
- [NVIDIA DGX Documentation](https://docs.nvidia.com/dgx/)
- [ARM64 PyTorch Guide](https://pytorch.org/get-started/locally/)

---

**Made with Bob** 🤖