"""
Voice management for TTS service.
Handles voice cloning, storage, and retrieval.
"""
import json
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, List
import time

from src.config import config
from src.utils.logger import get_logger
from src.utils.audio_utils import (
    load_audio_file,
    save_audio_file,
    validate_audio_file,
    get_audio_duration,
    audio_from_bytes
)
from src.tts_engine import engine

logger = get_logger(__name__)


class VoiceManager:
    """
    Manages custom voices for cloning.
    """
    
    def __init__(self, voice_dir: Optional[Path] = None):
        """
        Initialize voice manager.
        
        Args:
            voice_dir: Directory to store voice files
        """
        self.voice_dir = voice_dir or config.voice_cache_dir
        self.voice_dir.mkdir(parents=True, exist_ok=True)
        
        self.metadata_file = self.voice_dir / "voices.json"
        self.voices: Dict[str, Dict[str, Any]] = {}
        
        # Load existing voices
        self._load_metadata()
        
        logger.info(f"VoiceManager initialized: {len(self.voices)} voices loaded")
    
    def _load_metadata(self) -> None:
        """Load voice metadata from file."""
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, 'r') as f:
                    self.voices = json.load(f)
                logger.debug(f"Loaded metadata for {len(self.voices)} voices")
            except Exception as e:
                logger.error(f"Failed to load voice metadata: {e}")
                self.voices = {}
        else:
            self.voices = {}
    
    def _save_metadata(self) -> None:
        """Save voice metadata to file."""
        try:
            with open(self.metadata_file, 'w') as f:
                json.dump(self.voices, f, indent=2)
            logger.debug("Voice metadata saved")
        except Exception as e:
            logger.error(f"Failed to save voice metadata: {e}")
    
    def add_voice_from_file(
        self,
        voice_id: str,
        audio_path: Path,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Add a voice from an audio file.
        
        Args:
            voice_id: Unique identifier for the voice
            audio_path: Path to audio file
            description: Optional description
        
        Returns:
            Voice information dictionary
        """
        try:
            logger.info(f"Adding voice from file: {voice_id}")
            
            # Validate voice ID
            if voice_id == "default":
                raise ValueError("Cannot use 'default' as voice ID")
            
            if voice_id in self.voices:
                logger.warning(f"Voice {voice_id} already exists, will be replaced")
            
            # Validate audio file
            if not validate_audio_file(
                audio_path,
                max_duration=config.voice_sample_duration_max,
                min_duration=1.0
            ):
                raise ValueError("Invalid audio file")
            
            # Load and process audio
            audio, sample_rate = load_audio_file(audio_path, config.sample_rate)
            duration = get_audio_duration(audio, sample_rate)
            
            # Save to voice directory
            voice_file = self.voice_dir / f"{voice_id}.wav"
            save_audio_file(audio, voice_file, sample_rate)
            
            # Create voice metadata
            voice_info = {
                "voice_id": voice_id,
                "audio_path": str(voice_file),
                "description": description or f"Custom voice: {voice_id}",
                "duration": duration,
                "sample_rate": sample_rate,
                "created_at": time.time()
            }
            
            # Store metadata
            self.voices[voice_id] = voice_info
            self._save_metadata()
            
            # Add to TTS engine
            engine.add_voice(voice_id, voice_file, description)
            
            logger.info(f"Voice added successfully: {voice_id} (duration: {duration:.2f}s)")
            return voice_info
            
        except Exception as e:
            logger.error(f"Failed to add voice {voice_id}: {e}", exc_info=True)
            raise
    
    def add_voice_from_bytes(
        self,
        voice_id: str,
        audio_bytes: bytes,
        description: Optional[str] = None,
        format: str = "wav"
    ) -> Dict[str, Any]:
        """
        Add a voice from audio bytes.
        
        Args:
            voice_id: Unique identifier for the voice
            audio_bytes: Audio data as bytes
            description: Optional description
            format: Audio format
        
        Returns:
            Voice information dictionary
        """
        try:
            logger.info(f"Adding voice from bytes: {voice_id}")
            
            # Validate voice ID
            if voice_id == "default":
                raise ValueError("Cannot use 'default' as voice ID")
            
            # Convert bytes to audio
            audio, sample_rate = audio_from_bytes(audio_bytes, format)
            
            # Resample if needed
            if sample_rate != config.sample_rate:
                import librosa
                audio = librosa.resample(
                    audio,
                    orig_sr=sample_rate,
                    target_sr=config.sample_rate
                )
                sample_rate = config.sample_rate
            
            duration = get_audio_duration(audio, sample_rate)
            
            # Validate duration
            if duration > config.voice_sample_duration_max:
                raise ValueError(
                    f"Audio too long: {duration:.2f}s > {config.voice_sample_duration_max}s"
                )
            if duration < 1.0:
                raise ValueError(f"Audio too short: {duration:.2f}s < 1.0s")
            
            # Save to voice directory
            voice_file = self.voice_dir / f"{voice_id}.wav"
            save_audio_file(audio, voice_file, sample_rate)
            
            # Create voice metadata
            voice_info = {
                "voice_id": voice_id,
                "audio_path": str(voice_file),
                "description": description or f"Custom voice: {voice_id}",
                "duration": duration,
                "sample_rate": sample_rate,
                "created_at": time.time()
            }
            
            # Store metadata
            self.voices[voice_id] = voice_info
            self._save_metadata()
            
            # Add to TTS engine
            engine.add_voice(voice_id, voice_file, description)
            
            logger.info(f"Voice added successfully: {voice_id} (duration: {duration:.2f}s)")
            return voice_info
            
        except Exception as e:
            logger.error(f"Failed to add voice {voice_id}: {e}", exc_info=True)
            raise
    
    def remove_voice(self, voice_id: str) -> bool:
        """
        Remove a voice.
        
        Args:
            voice_id: Voice identifier to remove
        
        Returns:
            True if removed, False if not found
        """
        try:
            if voice_id == "default":
                raise ValueError("Cannot remove default voice")
            
            if voice_id not in self.voices:
                logger.warning(f"Voice not found: {voice_id}")
                return False
            
            # Get voice info
            voice_info = self.voices[voice_id]
            
            # Delete audio file
            audio_path = Path(voice_info["audio_path"])
            if audio_path.exists():
                audio_path.unlink()
            
            # Remove from metadata
            del self.voices[voice_id]
            self._save_metadata()
            
            # Remove from TTS engine
            engine.remove_voice(voice_id)
            
            logger.info(f"Voice removed: {voice_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to remove voice {voice_id}: {e}", exc_info=True)
            raise
    
    def get_voice(self, voice_id: str) -> Optional[Dict[str, Any]]:
        """
        Get voice information.
        
        Args:
            voice_id: Voice identifier
        
        Returns:
            Voice information dictionary or None if not found
        """
        if voice_id == "default":
            return {
                "voice_id": "default",
                "type": "built-in",
                "description": "Default XTTS voice"
            }
        
        return self.voices.get(voice_id)
    
    def list_voices(self) -> List[Dict[str, Any]]:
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
        
        for voice_id, info in self.voices.items():
            voices.append({
                "voice_id": voice_id,
                "type": "custom",
                "description": info.get("description", ""),
                "duration": info.get("duration"),
                "created_at": info.get("created_at")
            })
        
        return voices
    
    def cleanup_old_voices(self, max_voices: Optional[int] = None) -> int:
        """
        Remove oldest voices if limit exceeded.
        
        Args:
            max_voices: Maximum number of voices to keep
        
        Returns:
            Number of voices removed
        """
        max_voices = max_voices or config.max_voice_samples
        
        if len(self.voices) <= max_voices:
            return 0
        
        # Sort by creation time
        sorted_voices = sorted(
            self.voices.items(),
            key=lambda x: x[1].get("created_at", 0)
        )
        
        # Remove oldest voices
        removed_count = 0
        while len(self.voices) > max_voices:
            voice_id, _ = sorted_voices[removed_count]
            self.remove_voice(voice_id)
            removed_count += 1
        
        logger.info(f"Cleaned up {removed_count} old voices")
        return removed_count
    
    def get_storage_info(self) -> Dict[str, Any]:
        """
        Get storage information.
        
        Returns:
            Dictionary with storage information
        """
        total_size = 0
        for voice_info in self.voices.values():
            audio_path = Path(voice_info["audio_path"])
            if audio_path.exists():
                total_size += audio_path.stat().st_size
        
        return {
            "voice_count": len(self.voices),
            "total_size_mb": total_size / (1024 * 1024),
            "voice_dir": str(self.voice_dir)
        }


# Global voice manager instance
voice_manager = VoiceManager()

