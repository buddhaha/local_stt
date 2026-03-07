"""
Utility modules for TTS streaming service.
"""
from src.utils.logger import get_logger, setup_logger
from src.utils.audio_utils import (
    numpy_to_pcm16,
    pcm16_to_numpy,
    encode_audio_base64,
    decode_audio_base64,
    chunk_audio,
    load_audio_file,
    save_audio_file,
    audio_from_bytes,
    audio_to_bytes,
    normalize_audio,
    get_audio_duration,
    validate_audio_file,
)

__all__ = [
    "get_logger",
    "setup_logger",
    "numpy_to_pcm16",
    "pcm16_to_numpy",
    "encode_audio_base64",
    "decode_audio_base64",
    "chunk_audio",
    "load_audio_file",
    "save_audio_file",
    "audio_from_bytes",
    "audio_to_bytes",
    "normalize_audio",
    "get_audio_duration",
    "validate_audio_file",
]

