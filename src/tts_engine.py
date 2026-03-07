"""
TTS Engine wrapper for Coqui XTTS v2.
Handles model loading, inference, and voice cloning.
"""
import torch
import numpy as np
from pathlib import Path
from typing import Optional, Generator, Dict, Any
from threading import Lock
import time

from TTS.api import TTS

from src.config import config
from src.utils.logger import get_logger
from src.utils.audio_utils import normalize_audio, get_audio_duration

logger = get_logger(__name__)


class TTSEngine:
    """
    Singleton TTS engine wrapper for XTTS v2.
    Manages model loading, inference, and voice cloning.
    """
    
    _instance: Optional['TTSEngine'] = None
    _lock = Lock()
    
    def __new__(cls):
        """Ensure singleton pattern."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize TTS engine (only once)."""
        if hasattr(self, '_initialized'):
            return
        
        self._initialized = False
        self.model: Optional[TTS] = None
        self.device = config.device
        self.sample_rate = config.sample_rate
        self.voice_embeddings: Dict[str, Any] = {}
        self._model_lock = Lock()
        
        logger.info("TTS Engine initialized (model not loaded yet)")
    
    def load_model(self) -> None:
        """Load XTTS v2 model."""
        if self._initialized:
            logger.info("Model already loaded")
            return
        
        try:
            logger.info(f"Loading XTTS v2 model: {config.model_name}")
            logger.info(f"Device: {self.device}, FP16: {config.use_fp16}")
            
            start_time = time.time()
            
            # Initialize TTS model
            self.model = TTS(
                model_name=config.model_name,
                progress_bar=False,
                gpu=config.use_gpu
            )
            
            # Move to device
            if config.use_gpu and torch.cuda.is_available():
                self.model.to(self.device)
                logger.info(f"Model moved to {self.device}")
                
                # Enable FP16 if requested
                if config.use_fp16:
                    try:
                        self.model.synthesizer.tts_model.half()
                        logger.info("FP16 mode enabled")
                    except Exception as e:
                        logger.warning(f"Could not enable FP16: {e}")
            
            load_time = time.time() - start_time
            logger.info(f"Model loaded successfully in {load_time:.2f}s")
            
            # Warmup
            self._warmup()
            
            self._initialized = True
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}", exc_info=True)
            raise
    
    def _warmup(self) -> None:
        """Warmup model with a test inference."""
        try:
            logger.info("Warming up model...")
            start_time = time.time()
            
            # Run a quick inference
            _ = self.synthesize_text(
                text="Hello, this is a warmup.",
                voice_id="default",
                language="en"
            )
            
            warmup_time = time.time() - start_time
            logger.info(f"Warmup completed in {warmup_time:.2f}s")
            
        except Exception as e:
            logger.warning(f"Warmup failed: {e}")
    
    def synthesize_text(
        self,
        text: str,
        voice_id: str = "default",
        language: str = "en",
        speed: float = 1.0
    ) -> np.ndarray:
        """
        Synthesize text to audio.
        
        Args:
            text: Text to synthesize
            voice_id: Voice identifier (default or custom voice ID)
            language: Language code
            speed: Speech speed multiplier
        
        Returns:
            Audio as numpy array
        """
        if not self._initialized:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")
        
        try:
            with self._model_lock:
                start_time = time.time()
                
                # Get speaker embedding if custom voice
                speaker_wav = None
                if voice_id != "default" and voice_id in self.voice_embeddings:
                    speaker_wav = self.voice_embeddings[voice_id]["audio_path"]
                
                # Synthesize
                if speaker_wav:
                    # Voice cloning mode
                    audio = self.model.tts(
                        text=text,
                        speaker_wav=speaker_wav,
                        language=language
                    )
                else:
                    # Default voice mode - XTTS requires speaker parameter
                    # Use first available speaker from the model
                    audio = self.model.tts(
                        text=text,
                        language=language,
                        speaker="Claribel Dervla"  # Default XTTS speaker
                    )
                
                # Convert to numpy array if needed
                if isinstance(audio, list):
                    audio = np.array(audio, dtype=np.float32)
                elif torch.is_tensor(audio):
                    audio = audio.cpu().numpy()
                
                # Normalize audio
                audio = normalize_audio(audio)
                
                inference_time = time.time() - start_time
                duration = get_audio_duration(audio, self.sample_rate)
                rtf = inference_time / duration if duration > 0 else 0
                
                logger.debug(
                    f"Synthesized {len(text)} chars in {inference_time:.3f}s "
                    f"(audio: {duration:.2f}s, RTF: {rtf:.2f}x)"
                )
                
                return audio
                
        except Exception as e:
            logger.error(f"Synthesis failed: {e}", exc_info=True)
            raise
    
    def synthesize_streaming(
        self,
        text: str,
        voice_id: str = "default",
        language: str = "en",
        chunk_size: Optional[int] = None
    ) -> Generator[np.ndarray, None, None]:
        """
        Synthesize text and yield audio chunks.
        
        Args:
            text: Text to synthesize
            voice_id: Voice identifier
            language: Language code
            chunk_size: Size of audio chunks in samples
        
        Yields:
            Audio chunks as numpy arrays
        """
        if chunk_size is None:
            chunk_size = config.chunk_size_samples
        
        # Generate full audio
        audio = self.synthesize_text(text, voice_id, language)
        
        # Yield chunks
        for i in range(0, len(audio), chunk_size):
            chunk = audio[i:i + chunk_size]
            
            # Pad last chunk if needed
            if len(chunk) < chunk_size:
                chunk = np.pad(chunk, (0, chunk_size - len(chunk)), mode='constant')
            
            yield chunk
    
    def add_voice(
        self,
        voice_id: str,
        audio_path: Path,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Add a custom voice for cloning.
        
        Args:
            voice_id: Unique identifier for the voice
            audio_path: Path to reference audio file
            description: Optional description
        
        Returns:
            Voice information dictionary
        """
        try:
            logger.info(f"Adding voice: {voice_id}")
            
            # Validate audio file exists
            if not audio_path.exists():
                raise FileNotFoundError(f"Audio file not found: {audio_path}")
            
            # Store voice information
            voice_info = {
                "voice_id": voice_id,
                "audio_path": str(audio_path),
                "description": description or f"Custom voice: {voice_id}",
                "created_at": time.time()
            }
            
            self.voice_embeddings[voice_id] = voice_info
            
            logger.info(f"Voice added successfully: {voice_id}")
            return voice_info
            
        except Exception as e:
            logger.error(f"Failed to add voice {voice_id}: {e}", exc_info=True)
            raise
    
    def remove_voice(self, voice_id: str) -> bool:
        """
        Remove a custom voice.
        
        Args:
            voice_id: Voice identifier to remove
        
        Returns:
            True if removed, False if not found
        """
        if voice_id in self.voice_embeddings:
            del self.voice_embeddings[voice_id]
            logger.info(f"Voice removed: {voice_id}")
            return True
        return False
    
    def list_voices(self) -> list[Dict[str, Any]]:
        """
        List all available voices.
        
        Returns:
            List of voice information dictionaries
        """
        voices = [
            {
                "voice_id": "default",
                "type": "built-in",
                "description": "Default XTTS voice"
            }
        ]
        
        for voice_id, info in self.voice_embeddings.items():
            voices.append({
                "voice_id": voice_id,
                "type": "custom",
                "description": info.get("description", ""),
                "created_at": info.get("created_at")
            })
        
        return voices
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        Get model information.
        
        Returns:
            Dictionary with model information
        """
        info = {
            "model_name": config.model_name,
            "loaded": self._initialized,
            "device": self.device,
            "sample_rate": self.sample_rate,
            "fp16_enabled": config.use_fp16,
            "voices_loaded": len(self.voice_embeddings)
        }
        
        if config.use_gpu and torch.cuda.is_available():
            info["gpu_available"] = True
            info["gpu_name"] = torch.cuda.get_device_name(0)
            info["gpu_memory_allocated"] = f"{torch.cuda.memory_allocated(0) / 1024**3:.2f} GB"
            info["gpu_memory_reserved"] = f"{torch.cuda.memory_reserved(0) / 1024**3:.2f} GB"
        else:
            info["gpu_available"] = False
        
        return info
    
    def unload_model(self) -> None:
        """Unload model and free resources."""
        if self.model is not None:
            logger.info("Unloading model...")
            del self.model
            self.model = None
            
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            self._initialized = False
            logger.info("Model unloaded")


# Global engine instance
engine = TTSEngine()

