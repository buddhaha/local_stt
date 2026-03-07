"""
Audio processing utilities for TTS streaming service.
"""
import io
import base64
import numpy as np
import soundfile as sf
from typing import Optional, Tuple
from pathlib import Path

from src.utils.logger import get_logger

logger = get_logger(__name__)


def numpy_to_pcm16(audio: np.ndarray, sample_rate: int = 24000) -> bytes:
    """
    Convert numpy array to PCM 16-bit bytes.
    
    Args:
        audio: Audio data as numpy array (float32, range -1.0 to 1.0)
        sample_rate: Sample rate in Hz
    
    Returns:
        PCM 16-bit audio bytes
    """
    # Ensure audio is in correct range
    audio = np.clip(audio, -1.0, 1.0)
    
    # Convert to int16
    audio_int16 = (audio * 32767).astype(np.int16)
    
    return audio_int16.tobytes()


def pcm16_to_numpy(pcm_bytes: bytes, sample_rate: int = 24000) -> np.ndarray:
    """
    Convert PCM 16-bit bytes to numpy array.
    
    Args:
        pcm_bytes: PCM 16-bit audio bytes
        sample_rate: Sample rate in Hz
    
    Returns:
        Audio data as numpy array (float32, range -1.0 to 1.0)
    """
    # Convert bytes to int16 array
    audio_int16 = np.frombuffer(pcm_bytes, dtype=np.int16)
    
    # Convert to float32 in range -1.0 to 1.0
    audio_float = audio_int16.astype(np.float32) / 32767.0
    
    return audio_float


def encode_audio_base64(audio: np.ndarray, sample_rate: int = 24000) -> str:
    """
    Encode audio numpy array to base64 string (PCM 16-bit).
    
    Args:
        audio: Audio data as numpy array
        sample_rate: Sample rate in Hz
    
    Returns:
        Base64-encoded audio string
    """
    pcm_bytes = numpy_to_pcm16(audio, sample_rate)
    return base64.b64encode(pcm_bytes).decode('utf-8')


def decode_audio_base64(audio_b64: str, sample_rate: int = 24000) -> np.ndarray:
    """
    Decode base64 audio string to numpy array.
    
    Args:
        audio_b64: Base64-encoded audio string
        sample_rate: Sample rate in Hz
    
    Returns:
        Audio data as numpy array
    """
    pcm_bytes = base64.b64decode(audio_b64)
    return pcm16_to_numpy(pcm_bytes, sample_rate)


def chunk_audio(
    audio: np.ndarray,
    chunk_size: int,
    overlap: int = 0
) -> list[np.ndarray]:
    """
    Split audio into chunks.
    
    Args:
        audio: Audio data as numpy array
        chunk_size: Size of each chunk in samples
        overlap: Number of overlapping samples between chunks
    
    Returns:
        List of audio chunks
    """
    chunks = []
    step = chunk_size - overlap
    
    for i in range(0, len(audio), step):
        chunk = audio[i:i + chunk_size]
        if len(chunk) > 0:
            # Pad last chunk if needed
            if len(chunk) < chunk_size:
                chunk = np.pad(chunk, (0, chunk_size - len(chunk)), mode='constant')
            chunks.append(chunk)
    
    return chunks


def load_audio_file(
    file_path: Path,
    target_sample_rate: Optional[int] = None
) -> Tuple[np.ndarray, int]:
    """
    Load audio file and optionally resample.
    
    Args:
        file_path: Path to audio file
        target_sample_rate: Target sample rate (None to keep original)
    
    Returns:
        Tuple of (audio data, sample rate)
    """
    try:
        audio, sample_rate = sf.read(str(file_path), dtype='float32')
        
        # Convert stereo to mono if needed
        if len(audio.shape) > 1:
            audio = np.mean(audio, axis=1)
        
        # Resample if needed
        if target_sample_rate and sample_rate != target_sample_rate:
            import librosa
            audio = librosa.resample(
                audio,
                orig_sr=sample_rate,
                target_sr=target_sample_rate
            )
            sample_rate = target_sample_rate
        
        logger.debug(f"Loaded audio file: {file_path}, duration: {len(audio)/sample_rate:.2f}s")
        return audio, sample_rate
        
    except Exception as e:
        logger.error(f"Failed to load audio file {file_path}: {e}")
        raise


def save_audio_file(
    audio: np.ndarray,
    file_path: Path,
    sample_rate: int = 24000
) -> None:
    """
    Save audio to file.
    
    Args:
        audio: Audio data as numpy array
        file_path: Path to save audio file
        sample_rate: Sample rate in Hz
    """
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(file_path), audio, sample_rate)
        logger.debug(f"Saved audio file: {file_path}")
    except Exception as e:
        logger.error(f"Failed to save audio file {file_path}: {e}")
        raise


def audio_from_bytes(
    audio_bytes: bytes,
    format: str = "wav"
) -> Tuple[np.ndarray, int]:
    """
    Load audio from bytes.
    
    Args:
        audio_bytes: Audio data as bytes
        format: Audio format (wav, mp3, flac, etc.)
    
    Returns:
        Tuple of (audio data, sample rate)
    """
    try:
        audio, sample_rate = sf.read(io.BytesIO(audio_bytes), dtype='float32')
        
        # Convert stereo to mono if needed
        if len(audio.shape) > 1:
            audio = np.mean(audio, axis=1)
        
        return audio, sample_rate
        
    except Exception as e:
        logger.error(f"Failed to load audio from bytes: {e}")
        raise


def audio_to_bytes(
    audio: np.ndarray,
    sample_rate: int = 24000,
    format: str = "wav"
) -> bytes:
    """
    Convert audio to bytes.
    
    Args:
        audio: Audio data as numpy array
        sample_rate: Sample rate in Hz
        format: Audio format (wav, mp3, flac, etc.)
    
    Returns:
        Audio data as bytes
    """
    try:
        buffer = io.BytesIO()
        sf.write(buffer, audio, sample_rate, format=format.upper())
        buffer.seek(0)
        return buffer.read()
        
    except Exception as e:
        logger.error(f"Failed to convert audio to bytes: {e}")
        raise


def normalize_audio(audio: np.ndarray, target_level: float = -20.0) -> np.ndarray:
    """
    Normalize audio to target level in dB.
    
    Args:
        audio: Audio data as numpy array
        target_level: Target level in dB
    
    Returns:
        Normalized audio
    """
    # Calculate current RMS level
    rms = np.sqrt(np.mean(audio ** 2))
    
    if rms > 0:
        # Calculate target RMS
        target_rms = 10 ** (target_level / 20)
        
        # Apply gain
        gain = target_rms / rms
        audio = audio * gain
        
        # Clip to prevent clipping
        audio = np.clip(audio, -1.0, 1.0)
    
    return audio


def get_audio_duration(audio: np.ndarray, sample_rate: int) -> float:
    """
    Get audio duration in seconds.
    
    Args:
        audio: Audio data as numpy array
        sample_rate: Sample rate in Hz
    
    Returns:
        Duration in seconds
    """
    return len(audio) / sample_rate


def validate_audio_file(
    file_path: Path,
    max_duration: Optional[float] = None,
    min_duration: Optional[float] = None
) -> bool:
    """
    Validate audio file.
    
    Args:
        file_path: Path to audio file
        max_duration: Maximum duration in seconds
        min_duration: Minimum duration in seconds
    
    Returns:
        True if valid, False otherwise
    """
    try:
        audio, sample_rate = load_audio_file(file_path)
        duration = get_audio_duration(audio, sample_rate)
        
        if max_duration and duration > max_duration:
            logger.warning(f"Audio file too long: {duration:.2f}s > {max_duration}s")
            return False
        
        if min_duration and duration < min_duration:
            logger.warning(f"Audio file too short: {duration:.2f}s < {min_duration}s")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to validate audio file: {e}")
        return False

