"""
Speech-to-Text Engine using OpenAI Whisper
Handles audio transcription with support for multiple languages
"""

import os
import logging
import io
import tempfile
from typing import Optional, Dict, Any, AsyncGenerator
import torch
import whisper
import numpy as np
from pathlib import Path

from src.config import settings
from src.utils.logger import get_logger
from src.utils.audio_utils import pcm16_to_numpy, audio_to_bytes

logger = get_logger(__name__)


class STTEngine:
    """Speech-to-Text engine using Whisper model"""
    
    def __init__(self):
        self.model = None
        self.model_name = settings.whisper_model
        self.device = "cuda" if settings.use_gpu and torch.cuda.is_available() else "cpu"
        self.use_fp16 = settings.use_fp16 and self.device == "cuda"
        
        # Log GPU information
        if self.device == "cuda":
            gpu_name = torch.cuda.get_device_name(0)
            gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
            logger.info(f"STT Engine initialized with GPU: {gpu_name} ({gpu_memory:.1f} GB)")
            logger.info(f"CUDA available: {torch.cuda.is_available()}, FP16 enabled: {self.use_fp16}")
        else:
            logger.warning(f"STT Engine running on CPU - GPU not available or disabled")
    
    def load_model(self) -> None:
        """Load Whisper model"""
        try:
            logger.info(f"Loading Whisper model: {self.model_name}")
            
            # Download and load model
            self.model = whisper.load_model(
                self.model_name,
                device=self.device,
                download_root=settings.model_cache_dir
            )
            
            logger.info(f"Whisper model loaded successfully: {self.model_name}")
            
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {str(e)}")
            raise
    
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        task: str = "transcribe",
        **kwargs
    ) -> Dict[str, Any]:
        """
        Transcribe audio file to text
        
        Args:
            audio_path: Path to audio file
            language: Language code (e.g., 'en', 'es', 'fr'). Auto-detect if None
            task: 'transcribe' or 'translate' (translate to English)
            **kwargs: Additional Whisper parameters
            
        Returns:
            Dictionary with transcription results:
            {
                'text': str,           # Full transcription
                'segments': list,      # Timestamped segments
                'language': str,       # Detected/specified language
                'duration': float      # Audio duration in seconds
            }
        """
        if not self.model:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        try:
            logger.info(f"Transcribing audio: {audio_path}")
            
            # Transcribe with Whisper
            result = self.model.transcribe(
                audio_path,
                language=language,
                task=task,
                verbose=False,
                **kwargs
            )
            
            # Extract key information
            transcription = {
                'text': result['text'].strip(),
                'segments': [
                    {
                        'start': seg['start'],
                        'end': seg['end'],
                        'text': seg['text'].strip()
                    }
                    for seg in result.get('segments', [])
                ],
                'language': result.get('language', language or 'unknown'),
                'duration': result.get('segments', [{}])[-1].get('end', 0.0) if result.get('segments') else 0.0
            }
            
            logger.info(
                f"Transcription complete: {len(transcription['text'])} chars, "
                f"{len(transcription['segments'])} segments, "
                f"language: {transcription['language']}"
            )
            
            return transcription
            
        except Exception as e:
            logger.error(f"Transcription failed: {str(e)}")
            raise
    
    def transcribe_with_timestamps(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Transcribe with word-level timestamps
        
        Args:
            audio_path: Path to audio file
            language: Language code
            
        Returns:
            Dictionary with word-level timestamps
        """
        return self.transcribe(
            audio_path,
            language=language,
            word_timestamps=True
        )
    
    def detect_language(self, audio_path: str) -> Dict[str, Any]:
        """
        Detect language of audio file
        
        Args:
            audio_path: Path to audio file
            
        Returns:
            Dictionary with language detection results:
            {
                'language': str,           # Detected language code
                'language_name': str,      # Full language name
                'probability': float       # Confidence score
            }
        """
        if not self.model:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        try:
            logger.info(f"Detecting language: {audio_path}")
            
            # Load audio and detect language
            audio = whisper.load_audio(audio_path)
            audio = whisper.pad_or_trim(audio)
            
            # Make log-Mel spectrogram
            mel = whisper.log_mel_spectrogram(audio).to(self.device)
            
            # Detect language
            _, probs = self.model.detect_language(mel)
            detected_lang = max(probs, key=probs.get)
            
            result = {
                'language': detected_lang,
                'language_name': whisper.tokenizer.LANGUAGES.get(detected_lang, detected_lang),
                'probability': probs[detected_lang]
            }
            
            logger.info(
                f"Language detected: {result['language_name']} "
                f"({result['language']}) with {result['probability']:.2%} confidence"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Language detection failed: {str(e)}")
            raise
    
    async def transcribe_stream(
        self,
        audio_chunk: bytes,
        language: Optional[str] = None,
        sample_rate: int = 16000
    ) -> Dict[str, Any]:
        """
        Transcribe audio chunk for streaming/real-time transcription
        
        Args:
            audio_chunk: Raw PCM audio bytes (16-bit)
            language: Language code (e.g., 'en', 'es', 'fr'). Auto-detect if None
            sample_rate: Sample rate of audio chunk (default 16000 Hz)
            
        Returns:
            Dictionary with transcription results:
            {
                'text': str,           # Transcribed text
                'language': str,       # Detected/specified language
                'is_final': bool       # Whether this is a final result
            }
        """
        if not self.model:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        try:
            # Convert PCM bytes to numpy array (float32, normalized to [-1, 1])
            audio_np = np.frombuffer(audio_chunk, dtype=np.int16).astype(np.float32) / 32768.0
            
            # Resample to 16kHz if needed (Whisper's expected sample rate)
            if sample_rate != 16000:
                import librosa
                audio_np = librosa.resample(
                    audio_np,
                    orig_sr=sample_rate,
                    target_sr=16000
                )
            
            # Ensure audio is at least 1 second (Whisper requirement)
            min_samples = 16000  # 1 second at 16kHz
            if len(audio_np) < min_samples:
                # Pad with zeros if too short
                audio_np = np.pad(audio_np, (0, min_samples - len(audio_np)), mode='constant')
            
            # Transcribe directly from numpy array (no temp file needed)
            # Whisper's transcribe method accepts numpy arrays
            result = self.model.transcribe(
                audio_np,
                language=language,
                task='transcribe',
                verbose=False,
                fp16=self.use_fp16  # Use FP16 on GPU for faster inference
            )
            
            transcription = {
                'text': result['text'].strip(),
                'language': result.get('language', language or 'unknown'),
                'is_final': True  # Mark as final for now
            }
            
            logger.debug(f"Streaming transcription: '{transcription['text'][:50]}...'")
            
            return transcription
                    
        except Exception as e:
            logger.error(f"Streaming transcription failed: {str(e)}")
            raise
    
    def is_loaded(self) -> bool:
        """Check if model is loaded"""
        return self.model is not None
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get model information"""
        return {
            'model_name': self.model_name,
            'device': self.device,
            'loaded': self.is_loaded(),
            'supported_languages': list(whisper.tokenizer.LANGUAGES.keys()) if self.model else []
        }


# Global STT engine instance
stt_engine = STTEngine()

